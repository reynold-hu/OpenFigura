"""Collect shader facts and optional view-local DMS predictions without changing the model."""

from __future__ import annotations

from bisect import bisect_right
from itertools import accumulate
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from openfigura.backends import material_dms
from openfigura.core.glb_io import buffer_view_slice, read_glb
from openfigura.core.ops.common import _model
from openfigura.core.task import Task, sha256_file


def _index(items, index):
    if type(index) != int or not 0 <= index < len(items):
        raise ValueError("Invalid material or texture index")
    return items[index]


def _stats(channel, factor):
    if type(factor) not in (int, float) or not 0 <= factor <= 1:
        raise ValueError("Invalid PBR factor")
    if channel is None:
        return dict(factor=factor, median=factor)
    # Count each texel once. This is not an area-weighted surface measurement.
    cumulative = list(accumulate(channel.histogram()))
    size = cumulative[-1]
    if not size:
        raise ValueError("Empty texture")
    a = bisect_right(cumulative, (size - 1) // 2)
    b = bisect_right(cumulative, size // 2)
    return dict(factor=factor, median=factor * (a + b) / 510)


def _materials(doc, blob):
    result = []
    for i, m in enumerate(doc.get("materials", [])):
        p = m.get("pbrMetallicRoughness", {})
        tex = p.get("metallicRoughnessTexture")
        rough = metal = None
        if tex is not None:
            t = _index(doc["textures"], tex["index"])
            image = _index(doc["images"], t["source"])
            _index(doc["bufferViews"], image["bufferView"])
            offset, size, _ = buffer_view_slice(doc, blob, image["bufferView"])
            from PIL import Image

            with Image.open(
                io.BytesIO(blob[offset : offset + size]), formats=["PNG", "JPEG", "WEBP"]
            ) as src:
                if src.width * src.height > 16777216:
                    raise ValueError("Texture exceeds 16 megapixels")
                rgb = src.convert("RGB")
                rough, metal = rgb.getchannel("G"), rgb.getchannel("B")
        result.append(
            dict(
                index=i,
                name=m.get("name"),
                base_color_map="baseColorTexture" in p,
                source="atlas_including_padding" if tex is not None else "factors",
                metallic=_stats(metal, p.get("metallicFactor", 1)),
                roughness=_stats(rough, p.get("roughnessFactor", 1)),
                extensions=sorted(m.get("extensions", {})),
            )
        )
    return result


def view_summary(pixels):
    """Show view disagreement without interpreting label area as accuracy."""
    dominant = {}
    fractions = {}
    for view, counts in pixels.items():
        total = sum(counts.values())
        if total <= 0:
            raise ValueError("Empty foreground")
        fractions[view] = {name: count / total for name, count in counts.items()}
        dominant[view] = max(counts, key=counts.get)
    return dict(
        dominant=dominant,
        foreground_fraction=fractions,
        different_dominant_labels=len(set(dominant.values())) > 1,
        physics="unassigned",
    )


def _vision(src, out, facing):
    from openfigura.backends.blender import BlenderBackend

    model = os.getenv("OPENFIGURA_DMS_MODEL")
    if not model or not Path(model).is_file():
        return dict(status="unavailable", reason="Set OPENFIGURA_DMS_MODEL to DMS46_v1.pt")
    if sha256_file(Path(model)) != material_dms.MODEL_SHA256:
        raise ValueError("Unrecognized DMS46 checkpoint")
    render = BlenderBackend().render_views(
        src, out, views=["front", "side"], samples=6, facing_deg=facing, transparent=True
    )
    if render["exit_code"] or not all((out / f"{v}.png").is_file() for v in ("front", "side")):
        raise RuntimeError("Material preview render failed")
    worker = Path(material_dms.__file__).resolve()
    cmd = [
        os.getenv("OPENFIGURA_DMS_PYTHON") or sys.executable,
        str(worker),
        str(Path(model).resolve()),
        str(out.resolve()),
    ]
    with (out / "worker.log").open("wb") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
    pixels = json.loads((out / "views.json").read_text())
    return dict(
        status="advisory",
        summary=view_summary(pixels),
        model="DMS46_v1",
        model_sha256=material_dms.MODEL_SHA256,
        worker_sha256=sha256_file(worker),
        render=render,
        command=cmd,
        exit_code=0,
        pixels=pixels,
        scope="2D foreground only, no vertex labels",
    )


def material_probe(task: Task, artifact="model.glb", vision=False, facing=180):
    src = _model(task, artifact)
    if src.is_symlink() or src.parent.is_symlink() or not src.is_file():
        raise ValueError("Expected task-local GLB")
    if type(vision) is not bool or type(facing) is not int or facing not in (0, 90, 180, 270):
        raise ValueError("Invalid probe options")
    parent = task.root / "diagnostics"
    if parent.is_symlink():
        raise ValueError("Unsafe diagnostics directory")
    out = parent / ("materials-" + uuid.uuid4().hex)
    out.mkdir(parents=True)
    start = time.monotonic()
    report = dict(
        status="fail",
        artifact=artifact,
        source_sha256=sha256_file(src),
        directory=str(out.relative_to(task.root)),
        physics="unassigned",
        visual_approval="pending",
        vision={"status": "not_requested" if not vision else "fail"},
    )
    try:
        doc, blob, data = read_glb(src, exact_chunks=True)
        if hashlib.sha256(data).hexdigest() != report["source_sha256"]:
            raise ValueError("Input changed")
        report["materials"] = _materials(doc, blob)
        if vision:
            if any("uri" in item for item in doc.get("images", [])):
                raise ValueError("Vision requires embedded textures")
            report["vision"] = _vision(src, out, facing)
        if sha256_file(src) != report["source_sha256"]:
            raise ValueError("Input changed during material probe")
        report["status"] = "needs_review"
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        ImportError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as exc:
        report["error"] = str(exc)
    report["seconds"] = time.monotonic() - start
    report["files"] = {f.name: sha256_file(f) for f in out.iterdir() if f.is_file()}
    path = out / "report.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["report_sha256"] = sha256_file(path)
    task.record("material_probe", report)
    return report
