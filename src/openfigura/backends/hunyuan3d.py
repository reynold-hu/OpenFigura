"""Optional external Hunyuan3D-2 / 2.1 (Geometry + Multi-View PBR Paint) backend.

Discovered via ``OPENFIGURA_HUNYUAN3D_HOME`` (checkout of ``Tencent/Hunyuan3D-2``
or ``Hunyuan3D-2.1``) and ``OPENFIGURA_HUNYUAN3D_PYTHON`` (CUDA Python runtime).
Decouples high-resolution SDF shape generation from multi-view PBR texture
synthesis to overcome single-view facial blur and texture artifacts.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openfigura.backends import base
from openfigura.core import registry
from openfigura.core.registry import Capabilities

WORKER = Path(__file__).with_name("hunyuan3d_worker.py")
DEFAULT_PARAMS: dict[str, Any] = {
    "seed": 42,
    "steps": 50,
    "guidance_scale": 5.0,
    "octree_resolution": 384,
    "paint": True,
}


@dataclass
class Hunyuan3DBackend:
    id = "hunyuan3d"
    kind = "generate"

    def paths(self) -> tuple[Path | None, Path | None]:
        repo_env = os.environ.get("OPENFIGURA_HUNYUAN3D_HOME", "").strip()
        repo = Path(repo_env) if repo_env else None
        py_env = os.environ.get("OPENFIGURA_HUNYUAN3D_PYTHON", "").strip()
        py = Path(py_env) if py_env else None
        return repo, py

    def capabilities(self) -> Capabilities:
        repo, py = self.paths()
        missing = []
        if repo is None or not (repo / "hy3dgen").is_dir():
            missing.append("Hunyuan3D checkout with hy3dgen/ package (set OPENFIGURA_HUNYUAN3D_HOME)")
        if py is None or not py.is_file():
            missing.append("CUDA Python runtime (set OPENFIGURA_HUNYUAN3D_PYTHON)")
        if missing:
            return Capabilities(
                False,
                hardware="cuda",
                reason="missing: " + "; ".join(missing),
                notes=self._notes(repo, py),
            )
        probe = base.run(
            [str(py), "-c",
             "import torch; print('HY3D_READY', torch.__version__, 'CUDA', torch.cuda.is_available())"],
            timeout_s=60,
        )
        ready = probe.ok and "HY3D_READY" in probe.stdout_tail and "CUDA True" in probe.stdout_tail
        return Capabilities(
            ready,
            hardware="cuda" if ready else "cpu",
            reason="" if ready else "CUDA PyTorch runtime required: " + (probe.stderr_tail or probe.stdout_tail).strip(),
            notes=self._notes(repo, py),
        )

    def _notes(self, repo: Path | None, py: Path | None) -> dict[str, str]:
        notes = {
            "upstream": "Tencent/Hunyuan3D-2 / 2.1",
            "weights_license": "Tencent Hunyuan3D Community License (verify commercial terms before commercial delivery)",
            "pbr_paint": "true (multi-view texture synthesis when paint=True)",
            "vram_floor_gb": "12",
            "facing": "+Y",
            "render_facing_deg": "180",
            "limits": "Requires CUDA GPU (12-24 GB VRAM recommended for shape+paint) and user-fetched checkpoints.",
        }
        if repo is not None:
            notes["home"] = str(repo)
        if py is not None:
            notes["binary"] = str(py)
        return notes

    def generate(self, input_png: Path, output_glb: Path,
                 params: dict[str, Any] | None = None) -> dict[str, Any]:
        repo, py = self.paths()
        if repo is None or py is None:
            raise RuntimeError("hunyuan3d unavailable; run capabilities() first")
        merged = {**DEFAULT_PARAMS, **(params or {})}
        out = Path(output_glb).resolve()
        cfg_payload = {
            "home": str(repo.resolve()),
            "shape_model": os.environ.get("OPENFIGURA_HUNYUAN3D_MODEL") or "tencent/Hunyuan3D-2",
            "paint_model": os.environ.get("OPENFIGURA_HUNYUAN3D_PAINT_MODEL") or None,
            "input_image": str(Path(input_png).resolve()),
            "output_glb": str(out),
            "seed": merged["seed"],
            "steps": merged["steps"],
            "guidance_scale": merged["guidance_scale"],
            "octree_resolution": merged["octree_resolution"],
            "paint": bool(merged["paint"]),
        }
        cfg_path = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as handle:
                json.dump(cfg_payload, handle)
                cfg_path = Path(handle.name)
            timeout = merged.get("timeout_s") or 3600
            result = base.run([str(py), str(WORKER), str(cfg_path)], timeout_s=timeout, cwd=repo)
        finally:
            if cfg_path is not None:
                cfg_path.unlink(missing_ok=True)
        produced = bool(result.ok and out.is_file())
        return {
            "backend": self.id,
            **result.ledger(),
            "artifact": str(out),
            "paint": bool(merged["paint"]),
            "produced": produced,
        }


registry.register(
    "hunyuan3d",
    Hunyuan3DBackend,
    "image->high-detail GLB + multi-view PBR paint via Hunyuan3D-2/2.1 (optional CUDA)",
)
