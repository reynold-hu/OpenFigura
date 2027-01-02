"""Synthetic geometry only. No model, network, or Blender requirement."""

import json
import os
import struct

import pytest

from openfigura.core import engine
from openfigura.core.glb_io import pack_glb
from openfigura.core.task import Task, sha256_file


def face(index=1):
    data = bytes(36) + struct.pack("<B3xfff", index, 0.003, 0.004, 0)
    xyz = {"componentType": 5126, "type": "VEC3", "count": 3}
    sparse = {
        "count": 1,
        "indices": {"componentType": 5121, "bufferView": 1},
        "values": {"bufferView": 2},
    }
    prim = {"material": 0, "attributes": {"POSITION": 0}, "targets": [{"POSITION": 1}]}
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(data)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": i, "byteLength": n}
            for i, n in [(0, 36), (36, 1), (40, 12)]
        ],
        "accessors": [dict(xyz, bufferView=0), dict(xyz, sparse=sparse)],
        "nodes": [{"mesh": 0}],
        "meshes": [
            {"extras": {"targetNames": ["Fcl_EYE_Close"]}, "primitives": [prim]}
        ],
        "materials": [{"name": "N00_000_00_FaceEyeline_00_FACE"}],
    }
    return doc, data


def test_sparse_blink_binding_and_ledger(tmp_path):
    task = Task.create(tmp_path)
    doc, data = face()
    path = task.artifact("model.glb")
    path.write_bytes(pack_glb(doc, data))
    original = sha256_file(path)
    r = engine.avatar_audit(task)
    assert r["status"] == "incomplete" and r["skirt"]["status"] == "unknown"
    assert r["blink"]["status"] == "partial"
    assert r["blink"]["moving_roles"] == ["eyeline"]
    part = r["blink"]["parts"][0]
    assert (part["moved"], part["vertices"], part["max_mm"]) == (1, 3, 5)
    assert r["input_sha256"][path.name] == sha256_file(path) == original
    assert sha256_file(task.root / r["directory"] / "report.json") == r["report_sha256"]
    assert Task.open(task.root).entries[-1]["step"] == "avatar_audit"
    binding = {"morphTargetBinds": [{"node": 0, "index": 0, "weight": 0.5}]}
    doc["extensions"] = {"VRMC_vrm": {"expressions": {"preset": {"blink": binding}}}}
    task.artifact("other.vrm").write_bytes(pack_glb(doc, data))
    b = engine.avatar_audit(task, "other.vrm")
    assert b["blink"]["parts"][0]["max_mm"] == 2.5
    assert b["directory"] != r["directory"]


def test_unknown_roles_and_distinct_trousers(tmp_path):
    task = Task.create(tmp_path)
    doc, data = face()
    doc["materials"] = [
        {
            "name": "Atlas",
            "extras": {"mazatFabric": {"slot": "Bottoms", "label": "Jeans"}},
        }
    ]
    task.artifact("model.glb").write_bytes(pack_glb(doc, data))
    r = engine.avatar_audit(task)
    assert r["blink"]["status"] == "unknown"
    assert r["skirt"]["status"] == "not_applicable"
    assert r["status"] == "incomplete" and r["visual_approval"] == "pending"


def test_reject_out_of_range_sparse_index(tmp_path):
    task = Task.create(tmp_path)
    doc, data = face(3)
    task.artifact("model.glb").write_bytes(pack_glb(doc, data))
    r = engine.avatar_audit(task)
    assert r["status"] == "fail" and "sparse index" in r["error"]


def test_no_implicit_install(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENFIGURA_MAZAT_MODULES", raising=False)
    task = Task.create(tmp_path)
    doc, data = face()
    doc["materials"][0]["extras"] = {"mazatFabric": {"skirt": True, "key": "Panel.1"}}
    doc["animations"] = [{}]
    task.artifact("model.glb").write_bytes(pack_glb(doc, data))
    r = engine.avatar_audit(task)
    assert r["status"] == "incomplete" and r["skirt"]["status"] == "unavailable"


def test_local_files_only(tmp_path):
    task = Task.create(tmp_path)
    src = tmp_path / "ref.glb"
    src.write_bytes(pack_glb(*face()))
    task.artifact("link.glb").symlink_to(src)
    for name in ("../ref.glb", "link.glb", "subdir/file.glb", str(src), "motion.json"):
        with pytest.raises(ValueError):
            engine.avatar_audit(task, name)


def panel():
    """A single upright panel with a morph that reverses its oriented area."""
    blob = bytearray()
    views, accessors = [], []

    def add(values, kind, width, byte=False):
        blob.extend(bytes(-len(blob) % 4))
        data = struct.pack("<" + ("B" if byte else "f") * len(values), *values)
        accessors.append(
            {
                "count": len(values) // width,
                "bufferView": len(views),
                "componentType": 5121 if byte else 5126,
                "type": kind,
            }
        )
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob.extend(data)
        return len(views) - 1

    joints = [
        "J_Bip_" + side + "_" + leg + "Leg"
        for side in "LR"
        for leg in ("Upper", "Lower")
    ]
    coords = [(x, y, 0) for x in (0.1, -0.1) for y in (1, 0.5)]
    nodes = [{"name": name, "translation": pos} for name, pos in zip(joints, coords)]
    nodes.append({"name": "Body", "mesh": 0, "skin": 0})
    binds = add(
        [
            v
            for x, y, z in coords
            for v in (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, -z, 1)
        ],
        "MAT4",
        16,
    )
    shapes = []
    for i, z in enumerate((0, 0.1)):
        attrs = {
            "POSITION": add([-0.05, 0.7, z, 0.05, 0.7, z, 0, 0.9, z], "VEC3", 3),
            "TEXCOORD_0": add([0, 0, 1, 0, 0, 1], "VEC2", 2),
            "JOINTS_0": add([0] * 12, "VEC4", 4, True),
            "WEIGHTS_0": add([1, 0, 0, 0] * 3, "VEC4", 4),
        }
        target = add([0] * 7 + [-0.4 * i, 0], "VEC3", 3)
        shapes.append(
            {
                "material": i,
                "attributes": attrs,
                "indices": add([0, 1, 2], "SCALAR", 1, True),
                "targets": [{"POSITION": target}],
            }
        )
    times = add([0, 1], "SCALAR", 1)
    rotation = add([0, 0, 0, 1] * 2, "VEC4", 4)
    channels = [
        {"sampler": 0, "target": {"node": i, "path": "rotation"}} for i in range(4)
    ]
    channels.append({"sampler": 1, "target": {"node": 4, "path": "weights"}})
    samplers = [
        {"input": times, "output": rotation},
        {"input": times, "output": add([0, 1], "SCALAR", 1)},
    ]
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": views,
        "accessors": accessors,
        "nodes": nodes,
        "skins": [{"joints": list(range(4)), "inverseBindMatrices": binds}],
        "meshes": [{"primitives": shapes}],
        "materials": [
            {"name": "A_Body_00_SKIN"},
            {
                "name": "Dress",
                "extras": {"mazatFabric": {"skirt": True, "key": "Skirt.1"}},
            },
        ],
        "animations": [{"channels": channels, "samplers": samplers}],
    }
    return doc, blob


@pytest.mark.skipif(
    not os.getenv("OPENFIGURA_MAZAT_MODULES"), reason="local garment runtime optional"
)
def test_real_worker_applies_body_morph_before_skin(tmp_path):
    task = Task.create(tmp_path)
    doc, blob = panel()
    task.artifact("model.glb").write_bytes(pack_glb(doc, blob))
    r = engine.avatar_audit(task)
    assert r["status"] == "rejected", r
    piece = r["skirt"]["pieces"]["Skirt"]
    assert piece["warning_frames"] == [1]
    rows = json.loads((task.root / r["directory"] / piece["detail"]).read_text())[
        "rows"
    ]
    assert [row["flipped"] for row in rows] == [0, 100]
    doc["animations"][0]["channels"].pop(1)
    task.artifact("bad.glb").write_bytes(pack_glb(doc, blob))
    assert engine.avatar_audit(task, "bad.glb")["status"] == "fail"


@pytest.mark.skipif(
    not os.getenv("OPENFIGURA_MAZAT_MODULES"), reason="local garment runtime optional"
)
def test_squat_preview_preserves_source_and_rechecks_baked_output(tmp_path):
    import math

    task = Task.create(tmp_path)
    doc, blob = panel()
    prim = doc["meshes"][0]["primitives"]
    for p in prim:
        p.pop("targets")
    clip = doc["animations"][0]
    clip["channels"].pop()
    clip["samplers"].pop()
    doc["nodes"].append({"name": "J_Bip_C_Hips"})
    doc["skins"][0]["joints"].append(5)

    def replace(i, values):
        a = doc["accessors"][i]
        blob.extend(bytes(-len(blob) % 4))
        raw = struct.pack(
            "<" + ("B" if a["componentType"] == 5121 else "f") * len(values), *values
        )
        a["bufferView"] = len(doc["bufferViews"])
        doc["bufferViews"].append(
            {"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw)}
        )
        blob.extend(raw)
        doc["buffers"][0]["byteLength"] = len(blob)

    doc["accessors"][0]["count"] = 5
    replace(
        0,
        [
            v
            for x, y in ((0.1, 1), (0.1, 0.5), (-0.1, 1), (-0.1, 0.5), (0, 0))
            for v in (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, 0, 1)
        ],
    )
    replace(
        prim[1]["attributes"]["POSITION"],
        [-0.05, 0.7, 0.27, 0.05, 0.7, 0.27, 0, 0.9, 0.27],
    )
    replace(prim[0]["attributes"]["JOINTS_0"], [4, 0, 0, 0] * 3)
    replace(prim[1]["attributes"]["JOINTS_0"], [0, 0, 0, 0] * 2 + [4, 0, 0, 0])
    replace(clip["samplers"][0]["output"], [0, 0, 0, 1, -0.5, 0, 0, math.sqrt(0.75)])
    path = task.artifact("model.glb")
    data = pack_glb(doc, blob)
    path.write_bytes(data)
    result = engine.avatar_audit(task, preview=True)
    assert result["status"] == "rejected", result
    assert path.read_bytes() == data
    preview = result["preview"]
    assert preview["keys"] == 1 and preview["status"] == "needs_review", preview
    assert preview["recheck"]["pieces"]["Skirt"]["warning_frames"] == []
    assert (
        sha256_file(task.root / result["directory"] / preview["artifact"])
        == result["files"]["candidate.glb"]
    )
