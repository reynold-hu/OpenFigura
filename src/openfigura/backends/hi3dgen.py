"""Optional external Hi3DGen (MIT, ICCV 2025) normal-bridging image-to-3D backend.

Discovered via ``OPENFIGURA_HI3DGEN_HOME`` (checkout of ``ByteDance/Hi3DGen``)
and ``OPENFIGURA_HI3DGEN_PYTHON`` (CUDA Python environment with spconv/xformers).
Always persists the synthesized normal map beside the output GLB so geometry
evidence can be audited in the ledger.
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

WORKER = Path(__file__).with_name("hi3dgen_worker.py")
DEFAULT_PARAMS: dict[str, Any] = {
    "seed": 42,
    "res": 1024,
    "steps": 50,
    "guidance_scale": 3.0,
    "slat_steps": 6,
    "slat_guidance_scale": 3.0,
}


@dataclass
class Hi3DGenBackend:
    id = "hi3dgen"
    kind = "generate"

    def paths(self) -> tuple[Path | None, Path | None, Path | None]:
        repo_env = os.environ.get("OPENFIGURA_HI3DGEN_HOME", "").strip()
        repo = Path(repo_env) if repo_env else None
        py_env = os.environ.get("OPENFIGURA_HI3DGEN_PYTHON", "").strip()
        py = Path(py_env) if py_env else None
        weights_env = os.environ.get("OPENFIGURA_HI3DGEN_WEIGHTS", "").strip()
        weights = Path(weights_env) if weights_env else (repo / "weights" if repo is not None else None)
        return repo, py, weights

    def capabilities(self) -> Capabilities:
        repo, py, weights = self.paths()
        missing = []
        if repo is None or not (repo / "hi3dgen").is_dir():
            missing.append("Hi3DGen checkout with hi3dgen/ package (set OPENFIGURA_HI3DGEN_HOME)")
        if py is None or not py.is_file():
            missing.append("CUDA Python runtime (set OPENFIGURA_HI3DGEN_PYTHON)")
        if missing:
            return Capabilities(
                False,
                hardware="cuda",
                reason="missing: " + "; ".join(missing),
                notes=self._notes(repo, py, weights),
            )
        probe = base.run(
            [str(py), "-c",
             "import torch; print('HI3DGEN_READY', torch.__version__, 'CUDA', torch.cuda.is_available())"],
            timeout_s=60,
        )
        ready = probe.ok and "HI3DGEN_READY" in probe.stdout_tail and "CUDA True" in probe.stdout_tail
        return Capabilities(
            ready,
            hardware="cuda" if ready else "cpu",
            reason="" if ready else "CUDA PyTorch runtime required: " + (probe.stderr_tail or probe.stdout_tail).strip(),
            notes=self._notes(repo, py, weights),
        )

    def _notes(self, repo: Path | None, py: Path | None, weights: Path | None) -> dict[str, str]:
        notes = {
            "upstream": "ByteDance/Hi3DGen (MIT, ICCV 2025)",
            "geometry_only": "true",
            "normal_bridging": "true",
            "vram_floor_gb": "8",
            "facing": "+Y",
            "render_facing_deg": "180",
            "limits": "Geometry-only normal-bridging pipeline; requires CUDA + spconv/xformers.",
        }
        if repo is not None:
            notes["home"] = str(repo)
        if py is not None:
            notes["binary"] = str(py)
        if weights is not None:
            notes["weights"] = str(weights)
        return notes

    def generate(self, input_png: Path, output_glb: Path,
                 params: dict[str, Any] | None = None) -> dict[str, Any]:
        repo, py, weights = self.paths()
        if repo is None or py is None:
            raise RuntimeError("hi3dgen unavailable; run capabilities() first")
        merged = {**DEFAULT_PARAMS, **(params or {})}
        out = Path(output_glb).resolve()
        normal_map = out.with_name(out.stem + "_normal.png")
        cfg_payload = {
            "home": str(repo.resolve()),
            "weights_dir": str(weights.resolve()) if weights is not None else None,
            "input_image": str(Path(input_png).resolve()),
            "output_glb": str(out),
            "normal_map": str(normal_map),
            "seed": merged["seed"],
            "res": merged["res"],
            "steps": merged["steps"],
            "guidance_scale": merged["guidance_scale"],
            "slat_steps": merged["slat_steps"],
            "slat_guidance_scale": merged["slat_guidance_scale"],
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
            "normal_map": str(normal_map) if normal_map.is_file() else None,
            "produced": produced,
        }


registry.register(
    "hi3dgen",
    Hi3DGenBackend,
    "normal-bridging image->high-detail geometry GLB via Hi3DGen (MIT, optional CUDA)",
)
