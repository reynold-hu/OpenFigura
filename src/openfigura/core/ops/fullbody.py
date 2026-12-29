"""Full-body motion candidates on a fresh task-local copy."""

import json
from pathlib import Path
import shutil
import struct
import subprocess
import time
import uuid
from openfigura.core.task import Task, sha256_file


def fullbody(
    task: Task, artifact: str = "model.glb", profile: str = "humanoid"
) -> dict:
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
    result = dict(
        profile=profile,
        status="fail",
        visual_approval="pending",
        directory=str(out.relative_to(task.root)),
        source_sha256=sha256_file(src),
        audit_worker=sha256_file(worker),
    )
    try:
        from openfigura.backends import fullbody as solver

        blender = shutil.which("blender")
        if not blender:
            raise FileNotFoundError("Blender not on PATH")
        result["solver_sha256"] = sha256_file(Path(solver.__file__))
        result["binding"] = solver.run(src, out / "motion.glb", profile)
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
        result["reasons"] = rejection_reasons(check, result["binding"]["topology"])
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


def rejection_reasons(audit: dict, topology: dict) -> list[str]:
    if audit["samples"] != 121 or audit["pairs"] != 11:
        raise ValueError("Incomplete fullbody audit")
    reasons = []
    if topology["open_edges"]:
        reasons.append("open_edges")
    if audit["collision_frames"]:
        reasons.append("intersections")
    if audit["peak_doubled_edges"]:
        reasons.append("stretch")
    return reasons
