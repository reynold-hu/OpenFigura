"""Isolated external Python worker for Manifold (manifold3d, Apache-2.0) 3D-print ops.

Runs in ``OPENFIGURA_MANIFOLD_PYTHON`` (or any Python with ``manifold3d`` and
``numpy`` installed) without requiring ``openfigura`` in that environment.
Reads its JSON config path from ``sys.argv[-1]`` and writes a machine-readable
JSON report.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

import manifold3d
import numpy as np

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
INDEX_DTYPE = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}


def _read_glb_triangles(path: Path) -> tuple[np.ndarray, np.ndarray]:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError("file too small to be a GLB")
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != GLB_MAGIC or version != 2 or length != len(data):
        raise ValueError("invalid glTF 2.0 binary container")
    off = 12
    doc = None
    blob = b""
    while off + 8 <= len(data):
        size, kind = struct.unpack_from("<II", data, off)
        payload = data[off + 8: off + 8 + size]
        if kind == CHUNK_JSON:
            doc = json.loads(payload.decode("utf-8"))
        elif kind == CHUNK_BIN:
            blob = payload
        off += 8 + size
    if doc is None or not blob:
        raise ValueError("missing JSON or BIN chunk")

    all_verts = []
    all_tris = []
    v_offset = 0
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            attrs = prim.get("attributes") or {}
            if "POSITION" not in attrs:
                continue
            acc = doc["accessors"][int(attrs["POSITION"])]
            bv = doc["bufferViews"][int(acc["bufferView"])]
            start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
            count = int(acc["count"])
            stride = int(bv.get("byteStride", 0)) or 12
            if stride == 12:
                verts = np.frombuffer(blob, dtype="<f4", count=count * 3, offset=start).reshape((count, 3))
            else:
                verts = np.array([struct.unpack_from("<fff", blob, start + i * stride) for i in range(count)], dtype=np.float32)
            if "indices" in prim:
                iacc = doc["accessors"][int(prim["indices"])]
                ibv = doc["bufferViews"][int(iacc["bufferView"])]
                istart = int(ibv.get("byteOffset", 0)) + int(iacc.get("byteOffset", 0))
                icount = int(iacc["count"])
                dtype = INDEX_DTYPE[int(iacc["componentType"])]
                idx = np.frombuffer(blob, dtype=dtype, count=icount, offset=istart).astype(np.uint32)
            else:
                idx = np.arange(count, dtype=np.uint32)
            tris = idx.reshape((-1, 3)) + np.uint32(v_offset)
            all_verts.append(verts.astype(np.float32, copy=False))
            all_tris.append(tris)
            v_offset += count
    if not all_verts:
        raise ValueError("GLB contains no triangle primitives")
    return np.vstack(all_verts), np.vstack(all_tris)


def _write_glb_mesh(path: Path, verts: np.ndarray, tris: np.ndarray, name: str = "ManifoldMesh") -> None:
    verts = np.ascontiguousarray(verts, dtype="<f4")
    tris = np.ascontiguousarray(tris, dtype="<u4")
    # Compute smooth area-weighted vertex normals
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    normals = np.zeros_like(verts)
    np.add.at(normals, tris[:, 0], fn)
    np.add.at(normals, tris[:, 1], fn)
    np.add.at(normals, tris[:, 2], fn)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    safe = lengths > 1e-12
    normals = np.where(safe, normals / np.where(safe, lengths, 1.0), np.array([0.0, 1.0, 0.0], dtype=np.float32))
    normals = np.ascontiguousarray(normals, dtype="<f4")
    uvs = np.zeros((len(verts), 2), dtype="<f4")

    pos_bytes = verts.tobytes()
    norm_bytes = normals.tobytes()
    uv_bytes = uvs.tobytes()
    idx_bytes = tris.reshape(-1).tobytes()

    blob = bytearray()
    def _push(raw: bytes) -> tuple[int, int]:
        while len(blob) % 4:
            blob.append(0)
        off = len(blob)
        blob.extend(raw)
        return off, len(raw)

    po, pl = _push(pos_bytes)
    no, nl = _push(norm_bytes)
    uo, ul = _push(uv_bytes)
    io, il = _push(idx_bytes)
    while len(blob) % 4:
        blob.append(0)

    mins = [float(x) for x in verts.min(axis=0)]
    maxs = [float(x) for x in verts.max(axis=0)]
    flat_max = int(tris.max()) if tris.size else 0
    flat_min = int(tris.min()) if tris.size else 0
    doc = {
        "asset": {"version": "2.0", "generator": "OpenFigura Manifold worker"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "materials": [{
            "name": "PrintMaterial",
            "pbrMetallicRoughness": {
                "baseColorFactor": [0.82, 0.84, 0.88, 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.65,
            },
        }],
        "meshes": [{
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                "indices": 3,
                "material": 0,
                "mode": 4,
            }],
        }],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": po, "byteLength": pl, "target": 34962},
            {"buffer": 0, "byteOffset": no, "byteLength": nl, "target": 34962},
            {"buffer": 0, "byteOffset": uo, "byteLength": ul, "target": 34962},
            {"buffer": 0, "byteOffset": io, "byteLength": il, "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(verts), "type": "VEC3", "min": mins, "max": maxs},
            {"bufferView": 1, "componentType": 5126, "count": len(verts), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(verts), "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": int(tris.size), "type": "SCALAR",
             "min": [flat_min], "max": [flat_max]},
        ],
    }
    encoded = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("utf-8")
    encoded += b" " * ((-len(encoded)) % 4)
    total = 28 + len(encoded) + len(blob)
    payload = (
        struct.pack("<III", GLB_MAGIC, 2, total)
        + struct.pack("<II", len(encoded), CHUNK_JSON) + encoded
        + struct.pack("<II", len(blob), CHUNK_BIN) + bytes(blob)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _build_manifold(verts: np.ndarray, tris: np.ndarray, weld_eps: float) -> manifold3d.Manifold:
    if weld_eps > 0:
        quantized = np.round(verts / weld_eps).astype(np.int64)
        _, uniq_idx, inv = np.unique(quantized, axis=0, return_index=True, return_inverse=True)
        verts = verts[uniq_idx]
        tris = inv[tris].astype(np.uint32)
    else:
        _, uniq_idx, inv = np.unique(verts, axis=0, return_index=True, return_inverse=True)
        verts = verts[uniq_idx]
        tris = inv[tris].astype(np.uint32)
    # Remove degenerate triangles with repeated vertex indices
    valid = (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    tris = tris[valid]
    mesh = manifold3d.Mesh(vert_properties=verts.astype(np.float32), tri_verts=tris.astype(np.uint32))
    mesh.merge()
    return manifold3d.Manifold(mesh)


def _part_metrics(part: manifold3d.Manifold, unit_scale_mm: float) -> dict:
    bbox = part.bounding_box()  # (minx, miny, minz, maxx, maxy, maxz)
    dims_scene = [round(float(bbox[i + 3] - bbox[i]), 6) for i in range(3)]
    dims_mm = [round(d * unit_scale_mm, 3) for d in dims_scene]
    status = str(part.status())
    return {
        "status": status,
        "watertight": "NoError" in status and not part.is_empty(),
        "vertices": int(part.num_vert()),
        "triangles": int(part.num_tri()),
        "volume_scene3": round(float(part.volume()), 6),
        "surface_area_scene2": round(float(part.surface_area()), 6),
        "genus": int(part.genus()),
        "bbox_scene": [round(float(x), 6) for x in bbox],
        "dimensions_mm": dims_mm,
    }


def main() -> int:
    cfg = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
    op = cfg["operation"]
    unit_scale_mm = float(cfg.get("unit_scale_mm", 1000.0))
    weld_eps = float(cfg.get("weld_eps", 0.0))
    verts, tris = _read_glb_triangles(Path(cfg["input_glb"]))
    m = _build_manifold(verts, tris, weld_eps)
    status_str = str(m.status())
    ok_manifold = ("NoError" in status_str) and not m.is_empty()

    report: dict = {
        "backend": "manifold",
        "operation": op,
        "manifold_status": status_str,
        "watertight_solid": ok_manifold,
        "source_vertices": int(len(verts)),
        "source_triangles": int(len(tris)),
        "unit_scale_mm": unit_scale_mm,
        "weld_eps": weld_eps,
        "uv_preserved": False,
        "visual_approval": "pending",
    }
    if not ok_manifold:
        report["error"] = f"input mesh could not be converted to a valid watertight manifold ({status_str})"
        Path(cfg["report_path"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return 2

    if op == "watertight":
        out_mesh = m.to_mesh()
        out_path = Path(cfg["output_glb"])
        _write_glb_mesh(out_path, np.asarray(out_mesh.vert_properties)[:, :3], np.asarray(out_mesh.tri_verts), "WatertightMesh")
        report.update(_part_metrics(m, unit_scale_mm))
        report["output"] = str(out_path)
    elif op == "split":
        axis_map = {"x": 0, "y": 1, "z": 2}
        bbox = m.bounding_box()
        spans = [bbox[3] - bbox[0], bbox[4] - bbox[1], bbox[5] - bbox[2]]
        axis_name = cfg.get("axis", "auto")
        if axis_name == "auto":
            axis_idx = int(max(range(3), key=lambda i: spans[i]))
            axis_name = ("x", "y", "z")[axis_idx]
        else:
            axis_idx = axis_map[axis_name]
        offset = cfg.get("offset", "auto")
        if offset == "auto" or offset is None:
            offset_val = float(0.5 * (bbox[axis_idx] + bbox[axis_idx + 3]))
        else:
            offset_val = float(offset)
        normal = [0.0, 0.0, 0.0]
        normal[axis_idx] = 1.0
        half_a, half_b = m.split_by_plane(normal, offset_val)
        raw_parts = [p for p in (half_a, half_b) if not p.is_empty() and p.num_tri() > 0]
        if cfg.get("decompose_shells", False):
            expanded = []
            for p in raw_parts:
                expanded.extend(sub for sub in p.decompose() if not sub.is_empty() and sub.num_tri() > 0)
            raw_parts = expanded
        out_dir = Path(cfg["output_dir"])
        stem = cfg["stem"]
        parts_info = []
        for idx, part in enumerate(raw_parts, start=1):
            pmesh = part.to_mesh()
            pfile = out_dir / f"{stem}-part-{idx:02d}.glb"
            _write_glb_mesh(pfile, np.asarray(pmesh.vert_properties)[:, :3], np.asarray(pmesh.tri_verts), f"{stem}_part_{idx:02d}")
            parts_info.append({
                "index": idx,
                "file": pfile.name,
                **_part_metrics(part, unit_scale_mm),
            })
        report["split_plane"] = {"axis": axis_name, "normal": normal, "offset_scene": round(offset_val, 6)}
        report["part_count"] = len(parts_info)
        report["parts"] = parts_info
        report["assembly_note"] = (
            f"Cut along {axis_name.upper()}={offset_val:.4f} (scene units). "
            "No physical connectors (mortise/pins) were added; align cut faces directly or add pins in CAD/slicer."
        )
    else:
        raise ValueError(f"unsupported manifold operation: {op}")

    Path(cfg["report_path"]).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
