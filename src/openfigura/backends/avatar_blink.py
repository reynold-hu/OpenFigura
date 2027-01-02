"""Read per-material displacement at full blink without evaluating an armature."""

import math
import struct

from openfigura.core.glb_io import INDEX_TYPES, buffer_view_slice, read_scalar_indices

ROLES = {
    "FaceMouth": "mouth",
    "EyeIris": "iris",
    "EyeHighlight": "highlight",
    "Face": "skin",
    "EyeWhite": "sclera",
    "FaceBrow": "brow",
    "FaceEyeline": "eyeline",
}


def _item(seq, index):
    if type(index) is not int or not 0 <= index < len(seq):
        raise ValueError("Invalid glTF index")
    return seq[index]


def _values(doc, blob, desc, count, fmt, *, sparse=False):
    view = desc["bufferView"]
    _item(doc["bufferViews"], view)
    start, length, stride = buffer_view_slice(doc, blob, view)
    offset = desc.get("byteOffset", 0)
    record = struct.Struct("<" + fmt)
    if type(offset) is not int or offset < 0 or (sparse and stride):
        raise ValueError("Invalid accessor offset or stride")
    stride = stride or record.size
    if stride < record.size or offset + (count - 1) * stride + record.size > length:
        raise ValueError("Accessor outside buffer view")
    for i in range(count):
        yield record.unpack_from(blob, start + offset + i * stride)


def _deltas(doc, blob, index, count):
    a = _item(doc["accessors"], index)
    if (a["type"], a["componentType"], a["count"]) != ("VEC3", 5126, count):
        raise ValueError("Expected one FLOAT VEC3 delta per vertex")
    values = [(0.0, 0.0, 0.0)] * count
    if "bufferView" in a:
        values[:] = _values(doc, blob, a, count, "fff")
    if "sparse" in a:
        s = a["sparse"]
        n = s["count"]
        if type(n) is not int or not 0 < n <= count:
            raise ValueError("Invalid sparse count")
        keys = s["indices"]
        fmt, _ = INDEX_TYPES[keys["componentType"]]
        indices = _values(doc, blob, keys, n, fmt, sparse=True)
        updates = _values(doc, blob, s["values"], n, "fff", sparse=True)
        prev = -1
        for (i,), delta in zip(indices, updates, strict=True):
            if not prev < i < count:
                raise ValueError("Invalid or unordered sparse index")
            values[i] = delta
            prev = i
    if not all(math.isfinite(x) for v in values for x in v):
        raise ValueError("Non-finite morph delta")
    return values


def _bindings(doc):
    vrm = doc.get("extensions", {}).get("VRMC_vrm", {})
    preset = vrm.get("expressions", {}).get("preset", {})
    if "blink" in preset:
        return preset["blink"].get("morphTargetBinds", [])
    result = []
    for node, obj in enumerate(doc.get("nodes", [])):
        if "mesh" not in obj:
            continue
        m = _item(doc["meshes"], obj["mesh"])
        names = m.get("extras", {}).get("targetNames", [])
        hits = [
            i
            for i, name in enumerate(names)
            if name.lower() in ("blink", "fcl_eye_close")
        ]
        if len(hits) > 1:
            raise ValueError("Ambiguous blink morphs")
        if hits:
            result.append({"node": node, "index": hits[0]})
    return result


def measure_blink(doc, blob):
    """Combine VRM bindings before measuring unique referenced vertices per primitive."""
    binds = _bindings(doc)
    if not binds:
        return {"status": "unknown", "reason": "No supported bilateral blink binding"}
    by_node = {}
    for b in binds:
        weight = b.get("weight", 1.0)
        if type(weight) not in (int, float) or not 0 <= weight <= 1:
            raise ValueError("Invalid blink weight")
        if weight:
            by_node.setdefault(b["node"], []).append((b["index"], weight))
    parts = []
    for node, targets in by_node.items():
        obj = _item(doc["nodes"], node)
        mesh = _item(doc["meshes"], obj["mesh"])
        cache = {}
        for pi, p in enumerate(mesh["primitives"]):
            if "material" not in p:
                continue
            name = _item(doc["materials"], p["material"]).get("name", "")
            role = next(
                (value for key, value in ROLES.items() if key in name.split("_")), None
            )
            if not role:
                continue
            count = _item(doc["accessors"], p["attributes"]["POSITION"])["count"]
            if (
                type(count) is not int
                or not 0 < count <= 1_000_000
                or p.get("mode", 4) != 4
            ):
                raise ValueError("Expected a bounded triangle primitive")
            if "indices" in p:
                a = _item(doc["accessors"], p["indices"])
                if a.get("byteOffset", 0) < 0:
                    raise ValueError("Negative index offset")
                _item(doc["bufferViews"], a["bufferView"])
                ids = set(read_scalar_indices(doc, blob, p["indices"], count))
            else:
                if count % 3:
                    raise ValueError("Incomplete triangle")
                ids = range(count)
            streams = []
            for target, weight in targets:
                idx = _item(p["targets"], target).get("POSITION")
                if idx is None:
                    continue
                if (idx, count) not in cache:
                    cache[idx, count] = _deltas(doc, blob, idx, count)
                streams.append((cache[idx, count], weight))
            if not streams:
                continue
            distances = [
                math.hypot(
                    *(
                        sum(w * stream[i][axis] for stream, w in streams)
                        for axis in range(3)
                    )
                )
                for i in ids
            ]
            parts.append(
                {
                    "node": node,
                    "primitive": pi,
                    "role": role,
                    "material": name,
                    "vertices": len(ids),
                    "moved": sum(x > 1e-6 for x in distances),
                    "max_mm": round(max(distances) * 1000, 3),
                }
            )
    if not parts:
        return {
            "status": "unknown",
            "reason": "Blink lacks independently labelled face primitives",
        }
    roles = {p["role"] for p in parts}
    missing = sorted(set(ROLES.values()) - roles)
    return {
        "status": "partial" if missing else "measured",
        "parts": parts,
        "missing_roles": missing,
        "scope": "Local POSITION deltas at full blink in glTF metres, before skinning",
        "moving_roles": sorted({p["role"] for p in parts if p["moved"]}),
    }
