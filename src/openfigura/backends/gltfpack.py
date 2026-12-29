"""Optional external gltfpack (meshoptimizer, MIT) runtime optimization backend.

Wraps the standalone ``gltfpack`` CLI discovered via ``OPENFIGURA_GLTFPACK_BIN``
or ``PATH``. Never bundles binaries or modifies inputs in place. Conservative
defaults preserve node names, materials, and extras, and disable quantization
and simplification unless requested. Simplification regressions are measured by
OpenFigura's own topology/inspection checks rather than trusting CLI exit 0.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openfigura.backends import base
from openfigura.core import registry
from openfigura.core.registry import Capabilities

SUPPORTED_PARAMS = {
    "simplify_ratio",
    "simplify_error",
    "lock_border",
    "attribute_weights",
    "meshopt",
    "quantize",
    "keep_names",
    "keep_materials",
    "keep_extras",
    "keep_animation_sampling",
    "allow_topology_regression",
    "timeout_s",
}


def validate_pack_params(params: dict[str, Any] | None) -> dict[str, Any]:
    raw = dict(params or {})
    unknown = sorted(set(raw) - SUPPORTED_PARAMS)
    if unknown:
        raise ValueError(f"unsupported pack parameter(s): {unknown}")
    out: dict[str, Any] = {
        "simplify_ratio": raw.get("simplify_ratio"),
        "simplify_error": raw.get("simplify_error"),
        "lock_border": raw.get("lock_border", True),
        "attribute_weights": raw.get("attribute_weights", True),
        "meshopt": raw.get("meshopt", False),
        "quantize": raw.get("quantize", False),
        "keep_names": raw.get("keep_names", True),
        "keep_materials": raw.get("keep_materials", True),
        "keep_extras": raw.get("keep_extras", True),
        "keep_animation_sampling": raw.get("keep_animation_sampling", False),
        "allow_topology_regression": raw.get("allow_topology_regression", False),
        "timeout_s": raw.get("timeout_s", 600),
    }
    for key in ("lock_border", "attribute_weights", "meshopt", "quantize",
                "keep_names", "keep_materials", "keep_extras", "keep_animation_sampling", "allow_topology_regression"):
        if type(out[key]) is not bool:
            raise ValueError(f"{key} must be a boolean")
    ratio = out["simplify_ratio"]
    if ratio is not None:
        if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not math.isfinite(ratio) or not 0 < ratio <= 1:
            raise ValueError("simplify_ratio must be finite in (0, 1]")
        out["simplify_ratio"] = float(ratio)
    err = out["simplify_error"]
    if err is not None:
        if isinstance(err, bool) or not isinstance(err, (int, float)) or not math.isfinite(err) or not 0 <= err <= 1:
            raise ValueError("simplify_error must be finite in [0, 1]")
        out["simplify_error"] = float(err)
    timeout = out["timeout_s"]
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout_s must be a positive finite number")
    return out


@dataclass
class GltfpackBackend:
    id = "gltfpack"
    kind = "postprocess"

    def binary(self) -> Path | None:
        env = os.environ.get("OPENFIGURA_GLTFPACK_BIN")
        if env is not None:
            env = env.strip()
            if not env:
                return None
            p = Path(env)
            return p if p.is_file() else None
        found = base.which("gltfpack")
        return Path(found) if found else None

    def capabilities(self) -> Capabilities:
        binary = self.binary()
        if binary is None:
            return Capabilities(
                False,
                hardware="cpu",
                reason="gltfpack binary not found; set OPENFIGURA_GLTFPACK_BIN or put gltfpack on PATH",
                notes=self._notes(None),
            )
        return Capabilities(True, hardware="cpu", notes=self._notes(binary))

    def _notes(self, binary: Path | None) -> dict[str, str]:
        notes = {
            "upstream": "meshoptimizer / gltfpack (MIT)",
            "scope": "game/WebGL GLB runtime packing, meshopt compression, optional conservative simplification",
            "limits": "Not a watertight repair tool; simplification may introduce non-manifold/duplicate faces and is gated unless allow_topology_regression=True.",
        }
        if binary is not None:
            notes["binary"] = str(binary)
        return notes

    def build_command(self, input_glb: Path, output_glb: Path, params: dict[str, Any]) -> list[str]:
        binary = self.binary()
        if binary is None:
            raise RuntimeError("gltfpack unavailable; run capabilities() first")
        cfg = validate_pack_params(params)
        argv = [str(binary), "-i", str(input_glb), "-o", str(output_glb)]
        if not cfg["quantize"]:
            argv.append("-noq")
        if cfg["keep_names"]:
            argv.append("-kn")
        if cfg["keep_materials"]:
            argv.append("-km")
        if cfg["keep_extras"]:
            argv.append("-ke")
        if cfg["keep_animation_sampling"]:
            # Avoid gltfpack's default 30 Hz resampling and keep constant tracks.
            argv += ["-af", "0", "-ac"]
        if cfg["meshopt"]:
            argv.append("-cc")
        if cfg["simplify_ratio"] is not None:
            argv += ["-si", f"{cfg['simplify_ratio']:g}"]
            if cfg["lock_border"]:
                argv.append("-slb")
            if cfg["attribute_weights"]:
                argv.append("-sv")
            if cfg["simplify_error"] is not None:
                argv += ["-se", f"{cfg['simplify_error']:g}"]
        return argv

    def pack(self, input_glb: Path, output_glb: Path, params: dict[str, Any] | None = None) -> dict[str, Any]:
        cfg = validate_pack_params(params)
        argv = self.build_command(Path(input_glb), Path(output_glb), cfg)
        result = base.run(argv, timeout_s=cfg["timeout_s"])
        produced = bool(result.ok and Path(output_glb).is_file())
        return {
            "backend": self.id,
            **result.ledger(),
            "output": str(output_glb),
            "produced": produced,
        }


registry.register(
    "gltfpack",
    GltfpackBackend,
    "game/WebGL GLB runtime optimization & meshopt packing via gltfpack (MIT)",
)
