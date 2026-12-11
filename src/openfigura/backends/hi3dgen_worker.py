"""Isolated CUDA worker for ByteDance/Hi3DGen (MIT, ICCV 2025).

Runs inside ``OPENFIGURA_HI3DGEN_PYTHON`` with ``cwd=OPENFIGURA_HI3DGEN_HOME``.
Reads a JSON config path from ``sys.argv[-1]``, synthesizes the intermediate
normal map (persisted as evidence beside the output GLB), runs the Hi3DGen
pipeline, and exports the generated mesh to ``output_glb``.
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

    from hi3dgen.pipelines import Hi3DGenPipeline  # type: ignore[import-not-found]

    weights_dir = Path(cfg["weights_dir"]) if cfg.get("weights_dir") else (repo / "weights")
    model_id = str(weights_dir / "trellis-normal-v0-1") if (weights_dir / "trellis-normal-v0-1").is_dir() else "Stable-X/trellis-normal-v0-1"
    normal_id = str(weights_dir / "yoso-normal-v1-8-1") if (weights_dir / "yoso-normal-v1-8-1").is_dir() else "Stable-X/yoso-normal-v1-8-1"

    pipe = Hi3DGenPipeline.from_pretrained(model_id)
    pipe.cuda()
    predictor = torch.hub.load(
        "hugoycj/StableNormal",
        "StableNormal_turbo",
        yoso_version=normal_id,
        trust_repo=True,
    )

    image = Image.open(cfg["input_image"])
    pre = pipe.preprocess_image(image, resolution=int(cfg.get("res", 1024)))
    normal_image = predictor(pre, resolution=int(cfg.get("normal_res", 768)), match_input_resolution=True, data_type="object")
    normal_path = Path(cfg["normal_map"])
    normal_path.parent.mkdir(parents=True, exist_ok=True)
    normal_image.save(normal_path)

    outputs = pipe.run(
        normal_image,
        seed=int(cfg.get("seed", 42)),
        formats=["mesh"],
        preprocess_image=False,
        sparse_structure_sampler_params={
            "steps": int(cfg.get("steps", 50)),
            "cfg_strength": float(cfg.get("guidance_scale", 3.0)),
        },
        slat_sampler_params={
            "steps": int(cfg.get("slat_steps", 6)),
            "cfg_strength": float(cfg.get("slat_guidance_scale", 3.0)),
        },
    )
    mesh = outputs["mesh"][0]
    out_glb = Path(cfg["output_glb"])
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    mesh.to_trimesh().export(str(out_glb))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
