"""Full-body motion candidates on a fresh task-local copy."""

import json
import shutil
import struct
import subprocess
import time
import uuid
from pathlib import Path

from openfigura.core.task import Task, sha256_file


def eye_reference(task, model_digest):
    """Only reuse a source bound to this model by the task's own ledger."""
    inputs = {}
    for entry in task.entries:
        if entry.get("step") == "input":
            inputs[entry["sha256"]] = (entry["file"], entry["sha256"])
            continue
        if entry.get("status") != "pass":
            continue
        if entry["step"] == "preprocess" and entry.get("input_sha256") in inputs:
            inputs[entry["output_sha256"]] = inputs[entry["input_sha256"]]
        if entry.get("output_sha256") != model_digest:
            continue
        if entry["step"] == "refine_texture" and entry.get("tone") == "portrait":
            name, digest = entry.get("portrait_source"), entry.get("portrait_sha256")
        elif entry["step"] in ("generate", "verified_generation_cache"):
            name, digest = inputs.get(entry.get("input_sha256"), (None, None))
        else:
            continue
        if not name or not digest:
            continue
        path = task.root / name
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(task.root.resolve() / "input")
            or not path.is_file()
            or sha256_file(path) != digest
        ):
            raise ValueError("Original eye reference changed or missing")
        return path
    return None


def blink_reference(task, digest):
    """A guarded projection changes only colour, so follow its parent mesh."""
    reference = eye_reference(task, digest)
    if reference is not None:
        return reference
    for e in task.entries:
        if (
            e.get("step") == "refine_texture"
            and e.get("status") == "pass"
            and e.get("tone") == "guarded"
            and e.get("output_sha256") == digest
            and e.get("geometry_unchanged") is True
            and e.get("non_basecolor_buffers_identical") is True
        ):
            parent = task.artifact("model.glb")
            if (
                parent.is_file()
                and not parent.is_symlink()
                and sha256_file(parent) == e.get("input_sha256")
            ):
                reference = eye_reference(task, e["input_sha256"])
                if reference is not None:
                    return reference
    raise ValueError("Surface blink needs a ledger-linked original image")


def fullbody(
    task: Task,
    artifact: str = "model.glb",
    profile: str = "humanoid",
    *,
    finish: bool = False,
    preserve_face: bool = False,
    trim_support: bool = False,
    surface_blink: bool = False,
) -> dict:
    if type(surface_blink) is not bool or (surface_blink and not preserve_face):
        raise ValueError("surface_blink requires finish=True and preserve_face=True")
    if type(trim_support) is not bool or (trim_support and not finish):
        raise ValueError("trim_support requires finish=True")
    if type(preserve_face) is not bool or (preserve_face and not finish):
        raise ValueError("preserve_face requires finish=True")
    if type(finish) is not bool or (finish and profile != "humanoid"):
        raise ValueError("Character finishing requires the humanoid profile")
    if profile not in ("humanoid", "armor"):
        raise ValueError("Unsupported fullbody profile")
    if (
        Path(artifact).name != artifact
        or "\\" in artifact
        or not artifact.endswith(".glb")
    ):
        raise ValueError("Expected a task GLB filename")
    src = task.artifact(artifact)
    parent = task.root / "diagnostics"
    if (
        parent.is_symlink()
        or src.is_symlink()
        or src.parent.is_symlink()
        or not src.is_file()
    ):
        raise ValueError("Expected local task paths")
    out = parent / ("fullbody-" + uuid.uuid4().hex)
    out.mkdir(parents=True)
    worker = Path(__file__).resolve().parents[2] / "backends" / "fullbody_audit.py"
    start = time.monotonic()
    result = {
        "profile": profile,
        "preserve_face": preserve_face,
        "trim_support": trim_support,
        "surface_blink": surface_blink,
        "status": "fail",
        "visual_approval": "pending",
        "directory": str(out.relative_to(task.root)),
        "source_sha256": sha256_file(src),
        "audit_worker": sha256_file(worker),
    }
    try:
        from openfigura.backends import fullbody as solver

        blender = shutil.which("blender")
        if not blender:
            raise FileNotFoundError("Blender not on PATH")
        result["solver_sha256"] = sha256_file(Path(solver.__file__))
        reference = None
        if surface_blink:
            reference = blink_reference(task, result["source_sha256"])
        elif finish and not preserve_face:
            reference = eye_reference(task, result["source_sha256"])
        if reference:
            result["eye_reference_sha256"] = sha256_file(reference)
        baseline = out / ("base.glb" if finish else "motion.glb")
        result["binding"] = solver.run(src, baseline, profile)
        if finish:
            from openfigura.backends import (
                character_eyes,
                character_finish,
                skin_limits,
                socket_depth,
                socket_shading,
            )

            result["baseline_sha256"] = sha256_file(baseline)
            result["finish_workers"] = {
                Path(mod.__file__).name: sha256_file(Path(mod.__file__))
                for mod in (
                    character_finish,
                    skin_limits,
                    character_eyes,
                    socket_depth,
                    socket_shading,
                )
            }
            if surface_blink:
                for name in ("surface_blink.py", "blink_contact.py"):
                    result["finish_workers"][name] = sha256_file(worker.with_name(name))
            result["finish"] = character_finish.finish(
                baseline,
                out / "motion.glb",
                result["binding"]["profile"],
                None if preserve_face else reference,
                trim_support=trim_support,
                blink_reference=reference if surface_blink else None,
                blender=blender,
            )
            if preserve_face and (
                result["finish"].get("eye_mode") != "preserve"
                or result["finish"].get("eyes") != []
            ):
                raise ValueError("Unexpected eye reconstruction in preserve_face mode")
            if reference and sha256_file(reference) != result["eye_reference_sha256"]:
                raise ValueError("Eye reference changed during finishing")
            result["labels_sha256"] = sha256_file(out / "labels.npz")
        (out / "profile.json").write_text(json.dumps(result["binding"], indent=2))
        result["motion_sha256"] = sha256_file(out / "motion.glb")
        with (out / "audit.log").open("wb") as log:
            subprocess.run(
                [
                    blender,
                    "-b",
                    "--factory-startup",
                    "--disable-autoexec",
                    "-t",
                    "4",
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(worker),
                    "--",
                    str(out.resolve()),
                ],
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=1800,
            )
        check = json.loads((out / "audit.json").read_text())["summary"]
        result["audit_sha256"] = sha256_file(out / "audit.json")
        result["audit"] = check
        topology = result.get("finish", result["binding"])["topology"]
        result["reasons"] = rejection_reasons(
            check,
            topology,
            finish=finish,
            eyes=bool(result.get("finish", {}).get("eyes")),
        )
        if surface_blink:
            info = result["finish"].get("surface_blink", {})
            if (
                type(info.get("contact_pairs_after")) is not int
                or type(check.get("blink_intersection_frames")) is not int
                or check.get("blink_samples") != 121
                or check.get("blink_closed_samples") != 9
                or check.get("blink_restored") is not True
            ):
                raise ValueError("Incomplete surface blink audit")
            if info["contact_pairs_after"] or check["blink_intersection_frames"]:
                result["reasons"].append("surface_blink_intersections")
        result["status"] = "rejected" if result["reasons"] else "needs_review"
    except (
        ImportError,
        OSError,
        struct.error,
        ValueError,
        KeyError,
        IndexError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        result["error"] = str(error)
    result["seconds"] = time.monotonic() - start
    task.record("fullbody", result)
    return result


def rejection_reasons(
    audit: dict, topology: dict, *, finish: bool = False, eyes: bool = True
) -> list[str]:
    if audit["samples"] != 121 or audit["pairs"] != 11:
        raise ValueError("Incomplete fullbody audit")
    reasons = []
    if topology["open_edges"]:
        reasons.append("open_edges")
    if audit["collision_frames"]:
        reasons.append("intersections")
    if audit["peak_doubled_edges"]:
        reasons.append("stretch")
    if finish:
        for key in ("overused_edges", "collapsed_edges"):
            if topology[key]:
                reasons.append(key)
        for key, reason in (
            ("eye_collision_frames", "eye_intersections"),
            ("baseline_collision_frames", "baseline_intersections"),
        ):
            if key == "eye_collision_frames" and not eyes and audit.get(key) is None:
                continue
            if (
                type(audit.get(key)) is not int
                or not 0 <= audit[key] <= audit["samples"]
            ):
                raise ValueError("Incomplete character audit")
            if audit[key]:
                reasons.append(reason)
        if eyes:
            gap = audit.get("max_lid_gap_ratio")
            if (
                audit.get("closure_samples") != 9
                or type(gap) not in (int, float)
                or not 0 <= gap < float("inf")
            ):
                raise ValueError("Incomplete eyelid closure audit")
            if gap > 1e-5:
                reasons.append("incomplete_blink")
    return reasons
