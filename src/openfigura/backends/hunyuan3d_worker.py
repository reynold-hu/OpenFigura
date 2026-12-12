"""Isolated CUDA worker for Tencent Hunyuan3D-2 / 2.1 (Shape + Multi-View PBR Paint).

Runs inside ``OPENFIGURA_HUNYUAN3D_PYTHON`` with ``cwd=OPENFIGURA_HUNYUAN3D_HOME``.
Reads a JSON config path from ``sys.argv[-1]``, generates a high-resolution
mesh via ``Hunyuan3DDiTFlowMatchingPipeline``, optionally runs the multi-view
PBR ``Hunyuan3DPaintPipeline`` to synthesize sharp facial/material textures,
and exports ``output_glb``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import torch
from PIL import Image


def main() -> int:
    cfg = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
    repo = Path(cfg["home"]).resolve()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline  # type: ignore[import-not-found]

    shape_model = cfg.get("shape_model") or "tencent/Hunyuan3D-2"
    paint_model = cfg.get("paint_model") or shape_model
    seed = int(cfg.get("seed", 42))
    steps = int(cfg.get("steps", 50))
    guidance = float(cfg.get("guidance_scale", 5.0))
    octree_res = int(cfg.get("octree_resolution", 384))
    do_paint = bool(cfg.get("paint", True))

    image = Image.open(cfg["input_image"]).convert("RGBA")
    generator = torch.Generator(device="cuda").manual_seed(seed)

    pipe_shape = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(shape_model)
    mesh = pipe_shape(
        image=image,
        num_inference_steps=steps,
        guidance_scale=guidance,
        octree_resolution=octree_res,
        generator=generator,
    )[0]

    # Free shape model VRAM before running multi-view PBR texture synthesis.
    del pipe_shape
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    if do_paint:
        from hy3dgen.texgen import Hunyuan3DPaintPipeline  # type: ignore[import-not-found]
        pipe_paint = Hunyuan3DPaintPipeline.from_pretrained(paint_model)
        mesh = pipe_paint(mesh, image=image)

    out_glb = Path(cfg["output_glb"])
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(out_glb))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
