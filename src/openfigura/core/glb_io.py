"""Shared stdlib-only glTF 2.0 binary (GLB) container reader/writer.

Centralizes GLB header/chunk parsing, bufferView bounds checks, and fast
tightly-packed accessor decoding so inspection, printability, texture stats
and index editing do not drift on container validation rules.
"""
from __future__ import annotations

import array
import json
import struct
import sys
from pathlib import Path
from typing import Any

GLB_MAGIC = 0x46546C67  # "glTF"
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
INDEX_TYPES: dict[int, tuple[str, int]] = {
    5121: ("B", 1),
    5123: ("H", 2),
    5125: ("I", 4),
}


def _uint(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("index, offset and count must be nonnegative integers")
    return value


def parse_glb(data: bytes, *, strict_version: bool = False,
              strict_length: bool = False, strict_align: bool = False) -> tuple[int, int, list[tuple[int, bytes]]]:
    """Parse raw GLB bytes into ``(version, declared_length, chunks)``."""
    if len(data) < 12:
        raise ValueError("file too small to be a GLB")
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != GLB_MAGIC:
        raise ValueError(f"bad GLB magic 0x{magic:08x}")
    if strict_version and version != 2:
        raise ValueError("not a glTF 2.0 binary container")
    if strict_length and length != len(data):
        raise ValueError("GLB length field does not match file size")
    chunks: list[tuple[int, bytes]] = []
    offset = 12
    while offset < len(data):
        if offset + 8 > len(data):
            if strict_align:
                raise ValueError("truncated GLB chunk")
            break
        size, kind = struct.unpack_from("<II", data, offset)
        if strict_align and size % 4:
            raise ValueError("invalid GLB chunk length")
        if offset + 8 + size > len(data):
            if strict_length or strict_align:
                raise ValueError("truncated GLB chunk")
            break
        chunks.append((kind, data[offset + 8: offset + 8 + size]))
        offset += 8 + size
    return version, length, chunks


def read_glb_json(path: Path) -> tuple[dict, int, int, int]:
    """Return ``(doc, version, total_bytes, bin_bytes)`` from a GLB file."""
    data = Path(path).read_bytes()
    version, length, chunks = parse_glb(data)
    doc = None
    bin_bytes = 0
    for kind, payload in chunks:
        if kind == CHUNK_JSON:
            doc = json.loads(payload.decode("utf-8"))
        elif kind == CHUNK_BIN:
            bin_bytes = len(payload)
    if doc is None:
        raise ValueError("no JSON chunk found")
    return doc, version, length, bin_bytes


def read_glb(path: Path, *, require_embedded_buffer: bool = True,
             exact_chunks: bool = False) -> tuple[dict, bytes, bytes]:
    """Read a GLB v2 container and return ``(doc, bin_blob, raw_bytes)``."""
    data = Path(path).read_bytes()
    if exact_chunks and len(data) < 28:
        raise ValueError("invalid GLB container")
    _, _, chunks = parse_glb(
        data, strict_version=True, strict_length=True, strict_align=exact_chunks)
    if exact_chunks:
        if [kind for kind, _ in chunks] != [CHUNK_JSON, CHUNK_BIN]:
            raise ValueError("expected one JSON and one BIN chunk")
        doc = json.loads(chunks[0][1].decode("utf-8"))
        blob = chunks[1][1]
    else:
        doc = None
        blob = b""
        kinds = [kind for kind, _ in chunks]
        for kind, payload in chunks:
            if kind == CHUNK_JSON:
                doc = json.loads(payload.decode("utf-8"))
            elif kind == CHUNK_BIN:
                blob = payload
        if doc is None:
            raise ValueError("no JSON chunk found")
        if require_embedded_buffer and kinds.count(CHUNK_BIN) != 1:
            raise ValueError("expected exactly one BIN chunk")
    if require_embedded_buffer:
        buffers = doc.get("buffers", [])
        if len(buffers) != 1 or buffers[0].get("uri"):
            raise ValueError("one embedded buffer is required")
        byte_len = buffers[0].get("byteLength", -1)
        if _uint(byte_len) > len(blob):
            raise ValueError("buffer byteLength exceeds BIN chunk")
    return doc, blob, data


def pack_glb(doc: dict, blob: bytes | bytearray) -> bytes:
    """Serialize a glTF JSON dict and BIN payload into an aligned GLB v2 blob."""
    encoded = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("utf-8")
    encoded += b" " * ((-len(encoded)) % 4)
    padded_bin = bytes(blob)
    if len(padded_bin) % 4:
        padded_bin += b"\x00" * ((-len(padded_bin)) % 4)
    total = 28 + len(encoded) + len(padded_bin)
    return (
        struct.pack("<III", GLB_MAGIC, 2, total)
        + struct.pack("<II", len(encoded), CHUNK_JSON) + encoded
        + struct.pack("<II", len(padded_bin), CHUNK_BIN) + padded_bin
    )


def buffer_view_slice(doc: dict, blob: bytes, view_index: int) -> tuple[int, int, int]:
    """Validate and return ``(byteOffset, byteLength, byteStride)`` for an embedded bufferView."""
    view = doc["bufferViews"][view_index]
    if view.get("buffer", 0) != 0:
        raise ValueError("external buffers are unsupported")
    if "EXT_meshopt_compression" in view.get("extensions", {}):
        raise ValueError("meshopt compression is unsupported")
    offset = int(view.get("byteOffset", 0))
    length = int(view["byteLength"])
    stride = int(view.get("byteStride", 0))
    if offset < 0 or length < 0 or offset + length > len(blob):
        raise ValueError("bufferView outside BIN chunk")
    return offset, length, stride


def read_vec3_float(doc: dict, blob: bytes, accessor_index: int) -> list[tuple[float, float, float]]:
    """Decode a non-sparse FLOAT VEC3 accessor (fast path for tightly-packed data)."""
    accessor = doc["accessors"][accessor_index]
    if accessor.get("type") != "VEC3" or accessor.get("componentType") != 5126:
        raise ValueError("POSITION must be FLOAT VEC3")
    if "sparse" in accessor:
        raise ValueError("sparse POSITION accessors are unsupported")
    count = int(accessor.get("count", 0))
    if count <= 0:
        raise ValueError("POSITION accessor is empty")
    offset, length, stride = buffer_view_slice(doc, blob, int(accessor["bufferView"]))
    stride = stride or 12
    if stride < 12:
        raise ValueError("POSITION byteStride below 12")
    start = offset + int(accessor.get("byteOffset", 0))
    if start + (count - 1) * stride + 12 > offset + length:
        raise ValueError("POSITION accessor outside bufferView")
    view = memoryview(blob)
    if stride == 12:
        return list(struct.iter_unpack("<fff", view[start: start + count * 12]))
    return [struct.unpack_from("<fff", view, start + i * stride) for i in range(count)]


def read_scalar_indices(doc: dict, blob: bytes, accessor_index: int,
                        vertex_count: int) -> list[int]:
    """Decode a non-sparse SCALAR triangle index accessor and bounds-check against vertex_count."""
    accessor = doc["accessors"][accessor_index]
    if accessor.get("type") != "SCALAR" or "sparse" in accessor:
        raise ValueError("index accessor must be a nonsparse scalar")
    code, size = INDEX_TYPES.get(accessor.get("componentType"), (None, 0))
    if code is None:
        raise ValueError("unsupported index component type")
    count = int(accessor.get("count", 0))
    if count <= 0 or count % 3:
        raise ValueError("index count must be a positive multiple of 3")
    offset, length, stride = buffer_view_slice(doc, blob, int(accessor["bufferView"]))
    stride = stride or size
    if stride < size:
        raise ValueError("index byteStride below component size")
    start = offset + int(accessor.get("byteOffset", 0))
    if start + (count - 1) * stride + size > offset + length:
        raise ValueError("index accessor outside bufferView")
    view = memoryview(blob)
    if stride == size:
        arr = array.array(code)
        arr.frombytes(view[start: start + count * size])
        if sys.byteorder != "little" and size > 1:
            arr.byteswap()
        if arr and max(arr) >= vertex_count:
            raise ValueError("triangle index outside POSITION")
        return arr.tolist()
    values: list[int] = []
    fmt = "<" + code
    for i in range(count):
        value = struct.unpack_from(fmt, view, start + i * stride)[0]
        if value >= vertex_count:
            raise ValueError("triangle index outside POSITION")
        values.append(value)
    return values
