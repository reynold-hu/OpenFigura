"""Optional external TripoSG (MIT) single-view image-to-3D geometry backend.

Discovered via ``OPENFIGURA_TRIPOSG_HOME`` (checkout of
``VAST-AI-Research/TripoSG``) and ``OPENFIGURA_TRIPOSG_PYTHON`` (CUDA Python
environment). Never bundles weights or modifies upstream repositories.
Geometry-only output: textures are not synthesized by TripoSG itself.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openfigura.backends import base
from openfigura.core import registry
from openfigura.core.registry import Capabilities

DEFAULT_PARAMS: dict[str, Any] = {
    "seed": 42,
    "steps": 50,
    "guidance_scale": 7.0,
    "faces": -1,
}


@dataclass
class TripoSGBackend:
    id = "triposg"
    kind = "generate"

    def paths(self) -> tuple[Path | None, Path | None]:
        repo_env = os.environ.get("OPENFIGURA_TRIPOSG_HOME", "").strip()
        repo = Path(repo_env) if repo_env else None
        py_env = os.environ.get("OPENFIGURA_TRIPOSG_PYTHON", "").strip()
        py = Path(py_env) if py_env else None
        return repo, py

    def capabilities(self) -> Capabilities:
        repo, py = self.paths()
        missing = []
        if repo is None or not (repo / "scripts" / "inference_triposg.py").is_file():
            missing.append("TripoSG checkout with scripts/inference_triposg.py (set OPENFIGURA_TRIPOSG_HOME)")
        if py is None or not py.is_file():
            missing.append("CUDA Python runtime (set OPENFIGURA_TRIPOSG_PYTHON)")
        if missing:
            return Capabilities(
                False,
                hardware="cuda",
                reason="missing: " + "; ".join(missing),
                notes=self._notes(repo, py),
            )
        probe = base.run(
            [str(py), "-c",
             "import torch; print('TRIPOSG_READY', torch.__version__, 'CUDA', torch.cuda.is_available())"],
            timeout_s=60,
        )
        ready = probe.ok and "TRIPOSG_READY" in probe.stdout_tail and "CUDA True" in probe.stdout_tail
        return Capabilities(
            ready,
            hardware="cuda" if ready else "cpu",
            reason="" if ready else "CUDA PyTorch runtime required: " + (probe.stderr_tail or probe.stdout_tail).strip(),
            notes=self._notes(repo, py),
        )

    def _notes(self, repo: Path | None, py: Path | None) -> dict[str, str]:
        notes = {
            "upstream": "VAST-AI-Research/TripoSG (MIT)",
            "geometry_only": "true",
            "dtype": "fp16",
            "vram_floor_gb": "8",
            "facing": "+Y",
            "render_facing_deg": "180",
            "steps_default": str(DEFAULT_PARAMS["steps"]),
            "guidance_scale_default": str(DEFAULT_PARAMS["guidance_scale"]),
            "limits": "Outputs untextured geometry GLB; requires CUDA GPU (>=8 GB VRAM) and user-fetched HuggingFace weights.",
        }
        if repo is not None:
            notes["home"] = str(repo)
        if py is not None:
            notes["binary"] = str(py)
        return notes

    def build_command(self, input_image: Path, output_glb: Path, params: dict[str, Any]) -> list[str]:
        repo, py = self.paths()
        if repo is None or py is None:
            raise RuntimeError("triposg unavailable; run capabilities() first")
        merged = {**DEFAULT_PARAMS, **(params or {})}
        argv = [
            str(py), "-m", "scripts.inference_triposg",
            "--image-input", str(Path(input_image).resolve()),
            "--output-path", str(Path(output_glb).resolve()),
            "--seed", str(merged["seed"]),
            "--num-inference-steps", str(merged["steps"]),
            "--guidance-scale", str(merged["guidance_scale"]),
        ]
        faces = merged.get("faces")
        if faces is not None and int(faces) > 0:
            argv += ["--faces", str(int(faces))]
        return argv

    def generate(self, input_png: Path, output_glb: Path,
                 params: dict[str, Any] | None = None) -> dict[str, Any]:
        repo, _ = self.paths()
        argv = self.build_command(Path(input_png), Path(output_glb), params or {})
        timeout = (params or {}).get("timeout_s") or 3600
        result = base.run(argv, timeout_s=timeout, cwd=repo)
        produced = bool(result.ok and Path(output_glb).is_file())
        return {
            "backend": self.id,
            **result.ledger(),
            "artifact": str(output_glb),
            "produced": produced,
        }


registry.register(
    "triposg",
    TripoSGBackend,
    "single-view image->geometry GLB via TripoSG (MIT, optional CUDA)",
)
