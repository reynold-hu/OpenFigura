"""Optional external Instant Meshes (BSD-3-Clause) field-aligned quad retopology backend.

Discovered via ``OPENFIGURA_INSTANT_MESHES_BIN`` or ``Instant Meshes`` /
``instant-meshes`` on ``PATH``. Uses OpenFigura's stdlib GLB reader/writer to
bridge ``GLB -> OBJ -> Instant Meshes -> GLB`` with zero Blender dependency,
reporting exact quad/triangle face counts and honest UV-replacement status
(``requires_rebake=True``).
"""
from __future__ import annotations

import json
import math
import os
import struct
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openfigura.backends import base
from openfigura.core import registry
from openfigura.core.glb_io import pack_glb, read_glb, read_scalar_indices, read_vec3_float
from openfigura.core.registry import Capabilities

SUPPORTED_PARAMS = {
    "target_faces",
    "crease_deg",
    "smooth",
    "deterministic",
    "threads",
    "timeout_s",
}


def validate_retopo_params(params: dict[str, Any] | None) -> dict[str, Any]:
    raw = dict(params or {})
    unknown = sorted(set(raw) - SUPPORTED_PARAMS)
    if unknown:
        raise ValueError(f"unsupported instant-meshes parameter(s): {unknown}")
    target_faces = raw.get("target_faces", 10000)
    if type(target_faces) is not int or not 100 <= target_faces <= 2_000_000:
        raise ValueError("target_faces must be an integer in 100..2000000")
    crease = raw.get("crease_deg")
    if crease is not None:
        if isinstance(crease, bool) or not isinstance(crease, (int, float)) or not math.isfinite(crease) or not 0 <= crease <= 180:
            raise ValueError("crease_deg must be finite in 0..180")
        crease = float(crease)
    smooth = raw.get("smooth", 2)
    if type(smooth) is not int or not 0 <= smooth <= 20:
        raise ValueError("smooth must be an integer in 0..20")
    deterministic = raw.get("deterministic", True)
    if type(deterministic) is not bool:
        raise ValueError("deterministic must be a boolean")
    threads = raw.get("threads")
    if threads is not None and (type(threads) is not int or not 1 <= threads <= 256):
        raise ValueError("threads must be an integer in 1..256")
    timeout = raw.get("timeout_s", 1200)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout_s must be a positive finite number")
    return {
        "target_faces": target_faces,
        "crease_deg": crease,
        "smooth": smooth,
        "deterministic": deterministic,
        "threads": threads,
        "timeout_s": float(timeout),
    }


def glb_to_obj(glb_path: Path, obj_path: Path) -> tuple[int, int]:
    """Export embedded static GLB triangles into an ASCII Wavefront OBJ."""
    doc, blob, _ = read_glb(glb_path, require_embedded_buffer=True, exact_chunks=False)
    lines: list[str] = ["# Exported by OpenFigura for Instant Meshes\n"]
    vertex_offset = 0
    total_verts = 0
    total_tris = 0
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            attrs = prim.get("attributes") or {}
            if "POSITION" not in attrs:
                continue
            positions = read_vec3_float(doc, blob, int(attrs["POSITION"]))
            for x, y, z in positions:
                lines.append(f"v {x:.7g} {y:.7g} {z:.7g}\n")
            if "indices" in prim:
                indices = read_scalar_indices(doc, blob, int(prim["indices"]), len(positions))
            else:
                indices = list(range(len(positions)))
            for i in range(0, len(indices) - 2, 3):
                a = indices[i] + 1 + vertex_offset
                b = indices[i + 1] + 1 + vertex_offset
                c = indices[i + 2] + 1 + vertex_offset
                lines.append(f"f {a} {b} {c}\n")
                total_tris += 1
            vertex_offset += len(positions)
            total_verts += len(positions)
    if total_verts == 0 or total_tris == 0:
        raise ValueError("source GLB contains no exportable triangles")
    obj_path.write_text("".join(lines), encoding="utf-8")
    return total_verts, total_tris


def obj_to_glb(obj_path: Path, glb_path: Path) -> dict[str, int]:
    """Parse an OBJ (quads/triangles) and write a valid static glTF 2.0 GLB."""
    verts: list[tuple[float, float, float]] = []
    tris: list[tuple[int, int, int]] = []
    quad_faces = 0
    tri_faces = 0
    ngon_faces = 0
    for raw in obj_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("v "):
            parts = line.split()
            if len(parts) >= 4:
                verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif line.startswith("f "):
            parts = line.split()[1:]
            idx: list[int] = []
            for token in parts:
                v_str = token.split("/")[0]
                if not v_str:
                    continue
                vi = int(v_str)
                vi = vi - 1 if vi > 0 else len(verts) + vi
                idx.append(vi)
            if len(idx) == 3:
                tri_faces += 1
                tris.append((idx[0], idx[1], idx[2]))
            elif len(idx) == 4:
                quad_faces += 1
                tris.append((idx[0], idx[1], idx[2]))
                tris.append((idx[0], idx[2], idx[3]))
            elif len(idx) > 4:
                ngon_faces += 1
                for k in range(1, len(idx) - 1):
                    tris.append((idx[0], idx[k], idx[k + 1]))
    if not verts or not tris:
        raise ValueError("Instant Meshes OBJ output has no geometry")
    # Compute smooth per-vertex normals (area-weighted) in pure Python.
    nx = [0.0] * len(verts)
    ny = [0.0] * len(verts)
    nz = [0.0] * len(verts)
    for a, b, c in tris:
        ax, ay, az = verts[a]
        bx, by, bz = verts[b]
        cx, cy, cz = verts[c]
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx - ax, cy - ay, cz - az
        fnx = uy * vz - uz * vy
        fny = uz * vx - ux * vz
        fnz = ux * vy - uy * vx
        for i in (a, b, c):
            nx[i] += fnx
            ny[i] += fny
            nz[i] += fnz
    normals: list[tuple[float, float, float]] = []
    for i in range(len(verts)):
        length = math.sqrt(nx[i] * nx[i] + ny[i] * ny[i] + nz[i] * nz[i])
        if length > 1e-12:
            normals.append((nx[i] / length, ny[i] / length, nz[i] / length))
        else:
            normals.append((0.0, 1.0, 0.0))

    mins = [min(v[i] for v in verts) for i in range(3)]
    maxs = [max(v[i] for v in verts) for i in range(3)]
    pos_bytes = b"".join(struct.pack("<fff", *v) for v in verts)
    norm_bytes = b"".join(struct.pack("<fff", *n) for n in normals)
    # Placeholder zero UVs so inspect_glb recognizes structural attributes; report states requires_rebake=True.
    uv_bytes = b"\x00" * (len(verts) * 8)
    flat_idx = [i for tri in tris for i in tri]
    idx_bytes = struct.pack(f"<{len(flat_idx)}I", *flat_idx)

    blob = bytearray()
    def _append(data: bytes, target: int) -> tuple[int, int]:
        while len(blob) % 4:
            blob.append(0)
        off = len(blob)
        blob.extend(data)
        return off, len(data)

    pos_off, pos_len = _append(pos_bytes, 34962)
    norm_off, norm_len = _append(norm_bytes, 34962)
    uv_off, uv_len = _append(uv_bytes, 34962)
    idx_off, idx_len = _append(idx_bytes, 34963)
    while len(blob) % 4:
        blob.append(0)

    doc = {
        "asset": {"version": "2.0", "generator": "OpenFigura Instant Meshes bridge"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "RetopoMesh"}],
        "materials": [{
            "name": "DefaultRetopoPBR",
            "pbrMetallicRoughness": {
                "baseColorFactor": [0.8, 0.8, 0.8, 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.7,
            },
        }],
        "meshes": [{
            "name": "RetopoMesh",
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                "indices": 3,
                "material": 0,
                "mode": 4,
            }],
        }],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_off, "byteLength": pos_len, "target": 34962},
            {"buffer": 0, "byteOffset": norm_off, "byteLength": norm_len, "target": 34962},
            {"buffer": 0, "byteOffset": uv_off, "byteLength": uv_len, "target": 34962},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": idx_len, "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(verts), "type": "VEC3", "min": mins, "max": maxs},
            {"bufferView": 1, "componentType": 5126, "count": len(verts), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(verts), "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(flat_idx), "type": "SCALAR",
             "min": [min(flat_idx)], "max": [max(flat_idx)]},
        ],
    }
    glb_path.write_bytes(pack_glb(doc, blob))
    return {
        "vertices": len(verts),
        "quad_faces": quad_faces,
        "triangle_faces": tri_faces,
        "ngon_faces": ngon_faces,
        "output_triangles": len(tris),
    }


@dataclass
class InstantMeshesBackend:
    id = "instant-meshes"
    kind = "postprocess"

    def binary(self) -> Path | None:
        env = os.environ.get("OPENFIGURA_INSTANT_MESHES_BIN")
        if env is not None:
            env = env.strip()
            if not env:
                return None
            p = Path(env)
            return p if p.is_file() else None
        for name in ("instant-meshes", "Instant Meshes", "InstantMeshes"):
            found = base.which(name)
            if found:
                return Path(found)
        return None

    def capabilities(self) -> Capabilities:
        binary = self.binary()
        if binary is None:
            return Capabilities(
                False,
                hardware="cpu",
                reason="Instant Meshes binary not found; set OPENFIGURA_INSTANT_MESHES_BIN or put instant-meshes on PATH",
                notes=self._notes(None),
            )
        return Capabilities(True, hardware="cpu", notes=self._notes(binary))

    def _notes(self, binary: Path | None) -> dict[str, str]:
        notes = {
            "upstream": "wjakob/instant-meshes (BSD-3-Clause)",
            "operations": "retopo",
            "scope": "field-aligned quad-dominant retopology on static GLB geometry (CPU-only)",
            "limits": "Replaces topology and discards source UVs/textures (placeholder UVs emitted; run mesh uv + bake to restore textures).",
        }
        if binary is not None:
            notes["binary"] = str(binary)
        return notes

    def build_command(self, in_obj: Path, out_obj: Path, cfg: dict[str, Any]) -> list[str]:
        binary = self.binary()
        if binary is None:
            raise RuntimeError("instant-meshes unavailable; run capabilities() first")
        argv = [str(binary), str(in_obj), "-o", str(out_obj),
                "-f", str(cfg["target_faces"]), "-S", str(cfg["smooth"])]
        if cfg["deterministic"]:
            argv.append("-D")
        if cfg["crease_deg"] is not None:
            argv += ["-c", f"{cfg['crease_deg']:g}"]
        if cfg["threads"] is not None:
            argv += ["-t", str(cfg["threads"])]
        return argv

    def process(self, input_glb: Path, output_glb: Path, operation: str,
                params: dict[str, Any] | None = None) -> dict[str, Any]:
        if operation != "retopo":
            raise ValueError(f"instant-meshes only supports operation 'retopo', not {operation!r}")
        cfg = validate_retopo_params(params)
        output_glb = Path(output_glb)
        report_path = output_glb.with_suffix(".mesh-report.json")
        with tempfile.TemporaryDirectory(prefix="openfigura-im-") as tmp:
            in_obj = Path(tmp) / "input.obj"
            out_obj = Path(tmp) / "output.obj"
            src_verts, src_tris = glb_to_obj(Path(input_glb), in_obj)
            argv = self.build_command(in_obj, out_obj, cfg)
            result = base.run(argv, timeout_s=cfg["timeout_s"])
            if not result.ok or not out_obj.is_file():
                return {
                    "backend": self.id,
                    **result.ledger(),
                    "report": None,
                    "report_path": str(report_path),
                }
            counts = obj_to_glb(out_obj, output_glb)
        total_polys = counts["quad_faces"] + counts["triangle_faces"] + counts["ngon_faces"]
        report = {
            "backend": self.id,
            "operation": "retopo",
            "source_vertices": src_verts,
            "source_triangles": src_tris,
            "target_faces": cfg["target_faces"],
            **counts,
            "quad_fraction": round(counts["quad_faces"] / total_polys, 4) if total_polys else 0.0,
            "uv_preserved": False,
            "requires_rebake": True,
            "visual_approval": "pending",
        }
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return {
            "backend": self.id,
            **result.ledger(),
            "report": report,
            "report_path": str(report_path),
        }


registry.register(
    "instant-meshes",
    InstantMeshesBackend,
    "CPU field-aligned quad-dominant retopology via Instant Meshes (BSD-3-Clause)",
)
