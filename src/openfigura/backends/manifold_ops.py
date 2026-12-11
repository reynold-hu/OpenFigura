"""Optional external Manifold (manifold3d, Apache-2.0) 3D-printing backend.

Discovered via ``OPENFIGURA_MANIFOLD_PYTHON`` (or the current interpreter when
``manifold3d`` is installed). Never adds a core dependency to OpenFigura.
Provides two deterministic CPU 3D-printing operations:

- ``watertight``: clean & validate a closed solid manifold GLB.
- ``split``: plane-cut a solid manifold into printable sub-parts + assembly report.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openfigura.backends import base
from openfigura.core import registry
from openfigura.core.registry import Capabilities

WORKER = Path(__file__).with_name("manifold_worker.py")
OPERATIONS = ("watertight", "split")
SUPPORTED_PARAMS = {
    "axis",
    "offset",
    "weld_eps",
    "unit_scale_mm",
    "decompose_shells",
    "timeout_s",
}


def validate_print_prep_params(operation: str, params: dict[str, Any] | None) -> dict[str, Any]:
    if operation not in OPERATIONS:
        raise ValueError(f"unsupported print-prep operation {operation!r}; expected one of {list(OPERATIONS)}")
    raw = dict(params or {})
    unknown = sorted(set(raw) - SUPPORTED_PARAMS)
    if unknown:
        raise ValueError(f"unsupported print-prep parameter(s): {unknown}")
    axis = raw.get("axis", "auto")
    if axis not in {"auto", "x", "y", "z"}:
        raise ValueError("axis must be 'auto', 'x', 'y', or 'z'")
    offset = raw.get("offset", "auto")
    if offset is not None and offset != "auto":
        if isinstance(offset, bool) or not isinstance(offset, (int, float)) or not math.isfinite(offset):
            raise ValueError("offset must be 'auto' or a finite number")
        offset = float(offset)
    weld_eps = raw.get("weld_eps", 0.0)
    if isinstance(weld_eps, bool) or not isinstance(weld_eps, (int, float)) or not math.isfinite(weld_eps) or weld_eps < 0:
        raise ValueError("weld_eps must be a non-negative finite number")
    unit_scale_mm = raw.get("unit_scale_mm", 1000.0)
    if isinstance(unit_scale_mm, bool) or not isinstance(unit_scale_mm, (int, float)) or not math.isfinite(unit_scale_mm) or not 0 < unit_scale_mm <= 1_000_000:
        raise ValueError("unit_scale_mm must be finite in (0, 1e6]")
    decompose = raw.get("decompose_shells", False)
    if type(decompose) is not bool:
        raise ValueError("decompose_shells must be a boolean")
    timeout = raw.get("timeout_s", 600)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout_s must be a positive finite number")
    return {
        "axis": axis,
        "offset": offset,
        "weld_eps": float(weld_eps),
        "unit_scale_mm": float(unit_scale_mm),
        "decompose_shells": decompose,
        "timeout_s": float(timeout),
    }


@dataclass
class ManifoldBackend:
    id = "manifold"
    kind = "postprocess"

    def python_binary(self) -> Path | None:
        env = os.environ.get("OPENFIGURA_MANIFOLD_PYTHON")
        if env is not None:
            env = env.strip()
            if not env:
                return None
            p = Path(env)
            return p if p.is_file() else None
        if importlib.util.find_spec("manifold3d") is not None and importlib.util.find_spec("numpy") is not None:
            return Path(sys.executable)
        return None

    def capabilities(self) -> Capabilities:
        py = self.python_binary()
        if py is None:
            return Capabilities(
                False,
                hardware="cpu",
                reason="manifold3d runtime not found; install manifold3d+numpy in an external venv and set OPENFIGURA_MANIFOLD_PYTHON",
                notes=self._notes(None),
            )
        probe = base.run([str(py), "-c", "import manifold3d, numpy; print('MANIFOLD_READY')"], timeout_s=30)
        if not probe.ok or "MANIFOLD_READY" not in probe.stdout_tail:
            return Capabilities(
                False,
                hardware="cpu",
                reason="OPENFIGURA_MANIFOLD_PYTHON failed manifold3d+numpy import: " + (probe.stderr_tail or probe.stdout_tail).strip(),
                notes=self._notes(py),
            )
        return Capabilities(True, hardware="cpu", notes=self._notes(py))

    def _notes(self, py: Path | None) -> dict[str, str]:
        notes = {
            "upstream": "elalish/manifold / manifold3d (Apache-2.0)",
            "operations": "watertight,split",
            "scope": "CPU watertight manifold cleanup and planar split-to-print part export",
            "limits": "Requires input geometry that Manifold can form into a closed solid; does not add mechanical connectors or preserve source UVs.",
        }
        if py is not None:
            notes["binary"] = str(py)
        return notes

    def run_op(
        self,
        input_glb: Path,
        operation: str,
        output_dir: Path,
        stem: str,
        report_path: Path,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        py = self.python_binary()
        if py is None:
            raise RuntimeError("manifold unavailable; run capabilities() first")
        cfg = validate_print_prep_params(operation, params)
        output_dir = Path(output_dir)
        report_path = Path(report_path)
        payload = {
            "operation": operation,
            "input_glb": str(Path(input_glb).resolve()),
            "output_glb": str((output_dir / f"{stem}-watertight.glb").resolve()),
            "output_dir": str(output_dir.resolve()),
            "stem": stem,
            "report_path": str(report_path.resolve()),
            **cfg,
        }
        cfg_file = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as handle:
                json.dump(payload, handle)
                cfg_file = Path(handle.name)
            result = base.run([str(py), str(WORKER), str(cfg_file)], timeout_s=cfg["timeout_s"])
        finally:
            if cfg_file is not None:
                cfg_file.unlink(missing_ok=True)
        report = None
        if report_path.is_file():
            try:
                report = json.loads(report_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                report = None
        return {
            "backend": self.id,
            **result.ledger(),
            "report": report,
            "report_path": str(report_path),
        }


registry.register(
    "manifold",
    ManifoldBackend,
    "CPU watertight manifold cleanup & planar split-to-print via manifold3d (Apache-2.0)",
)
