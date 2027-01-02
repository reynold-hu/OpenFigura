"""Non-destructive face and garment diagnostics for local character assets."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import time
import uuid
from pathlib import Path

from openfigura.backends import avatar_blink
from openfigura.core.glb_io import buffer_view_slice, pack_glb, read_glb
from openfigura.core.task import Task, sha256_file

_ROOT = Path(__file__).resolve().parents[2]
_WORKER = _ROOT / "backends/avatar_skirt.mjs"
_SCORER = _ROOT / "_vendor/mazat/scorer.mjs"
_FIT = _ROOT / "_vendor/mazat/weights.mjs"
_CORRECTIVE = _ROOT / "backends/avatar_corrective.mjs"
_PACKAGES = {
    "three": "0.180.0",
    "fast-png": "8.0.0",
    "fflate": "0.8.4",
    "iobuffer": "6.0.2",
}


def _input(task, name, suffixes):
    if (
        not isinstance(name, str)
        or Path(name).name != name
        or "\\" in name
        or ":" in name
        or Path(name).suffix.lower() not in suffixes
    ):
        raise ValueError("Expected a task artifact filename")
    file = task.artifact(name)
    if file.is_symlink() or file.parent.is_symlink() or not file.is_file():
        raise ValueError("Missing or unsafe local artifact")
    return file.resolve()


def _garments(doc):
    fabrics = [m.get("extras", {}).get("mazatFabric") for m in doc.get("materials", [])]
    fabrics = [f for f in fabrics if f]
    pieces = set()
    for f in fabrics:
        if f.get("skirt") or (
            f.get("slot") == "Onepiece"
            and re.search(
                "dress|sheath|gown|yukata|robe|tunic|apron|academy uniform|travel coat|corset set",
                f.get("label", ""),
                re.IGNORECASE,
            )
        ):
            key = f["key"].split(".", 1)[0]
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", key):
                raise ValueError("Invalid garment ID")
            pieces.add(key)
    if pieces:
        return sorted(pieces), None
    bottoms = [f for f in fabrics if f.get("slot") == "Bottoms"]
    if (
        bottoms
        and all(
            re.search(
                r"\b(trousers|jeans|pants|shorts|slacks|chinos|leggings)\b",
                f.get("label", ""),
                re.IGNORECASE,
            )
            for f in bottoms
        )
        and not any(f.get("slot") == "Onepiece" for f in fabrics)
    ):
        return [], "not_applicable"
    return [], "unknown"


def _dependencies():
    node = shutil.which("node")
    home = os.environ.get("OPENFIGURA_MAZAT_MODULES")
    if not node or not home:
        return (
            None,
            "Set OPENFIGURA_MAZAT_MODULES to the trusted node_modules folder and put Node 22.13+ on PATH",
        )
    modules = Path(home).resolve()
    for package, version in _PACKAGES.items():
        manifest = modules / package / "package.json"
        if (
            not manifest.is_file()
            or json.loads(manifest.read_text(encoding="utf8")).get("version") != version
        ):
            return None, f"Expected {package}@{version} in OPENFIGURA_MAZAT_MODULES"
    version = subprocess.check_output(
        [node, "--version"], text=True, timeout=10, env=_node_env()
    ).strip()
    if tuple(map(int, version.lstrip("v").split(".")[:2])) < (22, 13):
        return None, "Node 22.13+ required"
    return (node, version, modules), None


def _node_env():
    return {
        k: v
        for k, v in os.environ.items()
        if k.upper() not in ("NODE_OPTIONS", "NODE_PATH")
    }


def _skirt(doc, src, motion, out, preview=False):
    pieces, missing = _garments(doc)
    if missing:
        return {
            "status": missing,
            "reason": "No identified skirt panels"
            if missing == "unknown"
            else "Separate non-skirt bottoms",
        }
    if motion is None and not doc.get("animations"):
        return {
            "status": "unknown",
            "pieces": pieces,
            "reason": "Provide normalized pose JSON for this static asset",
        }
    if motion and not doc.get("extensions", {}).get("VRMC_vrm"):
        raise ValueError("External poses require a VRM humanoid")
    deps, reason = _dependencies()
    if reason:
        return {"status": "unavailable", "reason": reason}
    node, version, modules = deps
    result = {
        "status": "measured",
        "mode": "normalized_poses" if motion else "embedded_keys",
        "node": version,
        "packages": _PACKAGES,
        "pieces": {},
        "scope": "Central panel area percentages and visible skin intersection length in mm. No continuous clearance guarantee.",
    }
    for piece in pieces:
        cmd = [
            node,
            "--permission",
            f"--allow-fs-read={modules}",
            f"--allow-fs-read={_WORKER}",
            f"--allow-fs-read={_SCORER}",
            f"--allow-fs-read={src}",
            f"--allow-fs-read={_FIT}",
            f"--allow-fs-read={_CORRECTIVE}",
        ]
        if motion:
            cmd.append(f"--allow-fs-read={motion}")
        cmd.extend(map(str, [_WORKER, modules, src, motion or "-", piece]))
        if preview:
            cmd.append("preview")
        path = out / ("skirt-" + piece + ".json")
        with (
            path.open("xb") as output,
            (out / ("skirt-" + piece + ".log")).open("xb") as log,
        ):
            run = subprocess.run(
                cmd,
                check=False,
                env=_node_env(),
                stdout=output,
                stderr=log,
                timeout=180,
            )
        if run.returncode:
            raise subprocess.CalledProcessError(run.returncode, cmd)
        raw = json.loads(path.read_text(encoding="utf8"))
        rows = raw["rows"]
        if not rows:
            raise ValueError("No motion samples measured")
        warnings = [r["frame"] for r in rows if r["warning"]]
        if warnings:
            result["status"] = "warning"
        result["pieces"][piece] = {
            "frames": len(rows),
            "limits": raw["limits"],
            "exit_code": run.returncode,
            "warning_frames": warnings,
            "detail": path.name,
            "peaks": {
                key: {
                    "frame": (peak := max(rows, key=lambda x: x[key]))["frame"],
                    "value": peak[key],
                }
                for key in raw["limits"]
            },
        }
    return result


def _bake(doc, blob, delta, frames):
    """Store inverse-skinned offsets on the original timeline, leaving other nodes untouched."""
    (body,) = [
        i for i, n in enumerate(doc["nodes"]) if n.get("name") == "Body" and "mesh" in n
    ]
    mesh = doc["meshes"][doc["nodes"][body]["mesh"]]
    (clip,) = doc["animations"]
    timing = next(
        clip["samplers"][ch["sampler"]]["input"]
        for ch in clip["channels"]
        if ch["target"]["path"] == "rotation"
    )
    data = bytearray(blob)

    def add(raw, kind, **metadata):
        data.extend(bytes(-len(data) % 4))
        view = {"buffer": 0, "byteOffset": len(data), "byteLength": len(raw)}
        data.extend(raw)
        doc["accessors"].append(
            {
                "bufferView": len(doc["bufferViews"]),
                "type": kind,
                "componentType": 5126,
                "count": len(raw) // (12 if kind == "VEC3" else 4),
                **metadata,
            }
        )
        doc["bufferViews"].append(view)
        return len(doc["accessors"]) - 1

    lengths = [
        doc["accessors"][p["attributes"]["POSITION"]]["count"]
        for p in mesh["primitives"]
    ]
    if (
        any(type(n) is not int or n <= 0 for n in lengths)
        or sum(lengths) * len(delta) > 8_000_000
    ):
        raise ValueError("Corrective size limit exceeded")
    zeros = {}
    names = []
    values = bytearray(frames * len(delta) * 4)
    for k, item in enumerate(delta):
        frame = item["frame"]
        names.append(f"Skirt_{frame:04d}")
        struct.pack_into("<f", values, 4 * (frame * len(delta) + k), 1.0)
        groups = {}
        for part, i, x, y, z in item["changes"]:
            groups.setdefault(part, []).append((i, x, y, z))
        for pi, (p, n) in enumerate(zip(mesh["primitives"], lengths, strict=True)):
            if pi in groups:
                buf = bytearray(n * 12)
                for i, x, y, z in groups[pi]:
                    struct.pack_into("<fff", buf, i * 12, x, y, z)
                columns = list(zip(*struct.iter_unpack("<fff", buf)))
                idx = add(
                    buf,
                    "VEC3",
                    min=list(map(min, columns)),
                    max=list(map(max, columns)),
                )
            else:
                if n not in zeros:
                    zeros[n] = add(bytes(n * 12), "VEC3", min=[0] * 3, max=[0] * 3)
                idx = zeros[n]
            p.setdefault("targets", []).append({"POSITION": idx})
    mesh.setdefault("extras", {})["targetNames"] = names
    mesh["weights"] = [0] * len(names)
    doc["nodes"][body].pop("weights", None)
    clip["channels"].append(
        {"sampler": len(clip["samplers"]), "target": {"node": body, "path": "weights"}}
    )
    clip["samplers"].append(
        {"input": timing, "output": add(values, "SCALAR"), "interpolation": "LINEAR"}
    )
    doc["buffers"][0]["byteLength"] = len(data)
    return pack_glb(doc, data)


def _preview(doc, blob, before, out):
    if before["status"] != "warning":
        return {"status": "skipped", "reason": "No measured skirt warnings"}
    (piece,) = before["pieces"].values()
    original = json.loads((out / piece["detail"]).read_text(encoding="utf8"))
    if "previewError" in original:
        return {"status": "skipped", "reason": original["previewError"]}
    delta = original.get("delta")
    if not delta:
        return {"status": "skipped", "reason": "No supported forward bend"}
    path = out / "candidate.glb"
    path.write_bytes(_bake(doc, blob, delta, len(original["rows"])))
    updated, _, _ = read_glb(path, exact_chunks=True)
    review = out / "recheck"
    review.mkdir()
    after = _skirt(updated, path, None, review)
    if after["status"] not in ("warning", "measured"):
        raise ValueError("Cannot verify corrective")
    (check,) = after["pieces"].values()
    rows = json.loads((review / check["detail"]).read_text(encoding="utf8"))["rows"]
    worse = [
        r["frame"]
        for r, old in zip(rows, original["rows"], strict=True)
        if r["seconds"] != old["seconds"]
        or any(r[key] > old[key] for key in original["limits"])
    ]
    return {
        "status": "rejected"
        if worse or after["status"] == "warning"
        else "needs_review",
        "artifact": path.name,
        "keys": len(delta),
        "regressed_frames": worse,
        "recheck": after,
        "directory": "recheck",
        "visual_approval": "pending",
    }


def avatar_audit(
    task: Task,
    artifact: str = "model.glb",
    motion: str | None = None,
    preview: bool = False,
) -> dict:
    src = _input(task, artifact, (".glb", ".vrm"))
    clip = None if motion is None else _input(task, motion, (".json",))
    parent = task.root / "diagnostics"
    if parent.is_symlink():
        raise ValueError("Unsafe diagnostics path")
    out = parent / ("avatar-" + uuid.uuid4().hex)
    out.mkdir(parents=True)
    start = time.monotonic()
    inputs = [src] + ([clip] if clip else [])
    report = {
        "status": "fail",
        "visual_approval": "pending",
        "artifact": artifact,
        "motion": motion,
        "directory": out.relative_to(task.root).as_posix(),
        "input_sha256": {f.name: sha256_file(f) for f in inputs},
        "workers": {
            p.name: sha256_file(p)
            for p in (
                Path(__file__),
                Path(avatar_blink.__file__),
                _SCORER,
                _WORKER,
                _FIT,
                _CORRECTIVE,
            )
        },
    }
    try:
        doc, blob, raw = read_glb(src, exact_chunks=True)
        if hashlib.sha256(raw).hexdigest() != report["input_sha256"][artifact]:
            raise ValueError("Model changed during read")
        if any("uri" in i for i in doc.get("images", [])):
            raise ValueError("Expected embedded images only")
        blob = blob[: doc["buffers"][0]["byteLength"]]
        for i in range(len(doc.get("bufferViews", []))):
            buffer_view_slice(doc, blob, i)
        report["blink"] = avatar_blink.measure_blink(doc, blob)
        can_bake = (
            preview
            and not clip
            and src.suffix.lower() == ".glb"
            and len(_garments(doc)[0]) == 1
        )
        report["skirt"] = _skirt(doc, src, clip, out, can_bake)
        if preview:
            report["preview"] = (
                _preview(doc, blob, report["skirt"], out)
                if can_bake
                else {
                    "status": "skipped",
                    "reason": "Requires a baked GLB with one identified skirt",
                }
            )
        if any(sha256_file(f) != report["input_sha256"][f.name] for f in inputs):
            raise ValueError("Input changed during inspection")
        skirt = report["skirt"]["status"]
        if skirt == "warning":
            report["status"] = "rejected"
        elif (
            skirt in ("unknown", "unavailable")
            or report["blink"]["status"] != "measured"
        ):
            report["status"] = "incomplete"
        else:
            report["status"] = "needs_review"
    except subprocess.CalledProcessError as exc:
        report.update(
            error="Garment worker failed. See the diagnostic log.",
            exit_code=exc.returncode,
        )
    except (
        ValueError,
        KeyError,
        IndexError,
        OverflowError,
        TypeError,
        AttributeError,
        struct.error,
        OSError,
        subprocess.SubprocessError,
    ) as exc:
        report["error"] = str(exc)
    report["seconds"] = time.monotonic() - start
    report["files"] = {
        f.relative_to(out).as_posix(): sha256_file(f)
        for f in out.rglob("*")
        if f.is_file()
    }
    path = out / "report.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
    report["report_sha256"] = sha256_file(path)
    task.record("avatar_audit", report)
    return report
