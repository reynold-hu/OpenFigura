"""Unit & engine integration tests for gltfpack, Instant Meshes, Manifold, TripoSG, and Hi3DGen."""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

import pytest

from openfigura.backends.gltfpack import GltfpackBackend, validate_pack_params
from openfigura.backends.hi3dgen import Hi3DGenBackend
from openfigura.backends.instant_meshes import (
    InstantMeshesBackend,
    glb_to_obj,
    obj_to_glb,
)
from openfigura.backends.manifold_ops import ManifoldBackend, validate_print_prep_params
from openfigura.backends.triposg import TripoSGBackend
from openfigura.core import engine, registry
from openfigura.core.glb_io import pack_glb
from openfigura.core.inspect import inspect_glb
from openfigura.core.registry import Capabilities
from openfigura.core.task import Task, sha256_file


def _write_png(path: Path, w: int = 512, h: int = 512) -> None:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))
    header = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    raw = (b"\x00" + b"\x90\x90\x90\xff" * w) * h
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(raw, level=1)) + chunk(b"IEND", b""))


def _write_tetra_glb(path: Path, duplicate_face: bool = False) -> None:
    """Create a valid closed tetrahedron GLB (watertight unless duplicate_face=True)."""
    verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    norms = [(0.0, 1.0, 0.0)] * 4
    uvs = [(0.0, 0.0)] * 4
    tris = [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)]
    if duplicate_face:
        tris.append((0, 2, 1))
    pos_b = b"".join(struct.pack("<fff", *v) for v in verts)
    nrm_b = b"".join(struct.pack("<fff", *n) for n in norms)
    uv_b = b"".join(struct.pack("<ff", *u) for u in uvs)
    flat = [i for t in tris for i in t]
    idx_b = struct.pack(f"<{len(flat)}I", *flat)
    blob = pos_b + nrm_b + uv_b + idx_b
    doc = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1.0]}}],
        "meshes": [{"primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
            "indices": 3, "material": 0, "mode": 4,
        }]}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_b)},
            {"buffer": 0, "byteOffset": len(pos_b), "byteLength": len(nrm_b)},
            {"buffer": 0, "byteOffset": len(pos_b) + len(nrm_b), "byteLength": len(uv_b)},
            {"buffer": 0, "byteOffset": len(pos_b) + len(nrm_b) + len(uv_b), "byteLength": len(idx_b)},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": 4, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(flat), "type": "SCALAR"},
        ],
    }
    path.write_bytes(pack_glb(doc, blob))


# -------------------- gltfpack --------------------

def test_gltfpack_command_and_unavailable_probe(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFIGURA_GLTFPACK_BIN", "")
    b = GltfpackBackend()
    assert not b.capabilities().available
    fake_bin = tmp_path / "gltfpack"
    fake_bin.write_text("fake", encoding="utf-8")
    monkeypatch.setenv("OPENFIGURA_GLTFPACK_BIN", str(fake_bin))
    assert b.capabilities().available
    argv = b.build_command(tmp_path / "in.glb", tmp_path / "out.glb",
                           {"simplify_ratio": 0.5, "meshopt": True})
    assert argv[0] == str(fake_bin)
    assert "-af" not in argv
    motion = b.build_command(tmp_path/"in.glb", tmp_path/"out.glb", {"keep_animation_sampling": True})
    assert motion[motion.index("-af")+1] == "0" and "-ac" in motion
    assert "-noq" in argv and "-kn" in argv and "-km" in argv and "-ke" in argv
    assert "-cc" in argv and "-si" in argv and "-slb" in argv and "-sv" in argv


def test_engine_pack_passes_and_guards_topology_regression(tmp_path, monkeypatch):
    class _FakeGltfpack:
        id = "gltfpack"
        kind = "postprocess"
        def __init__(self, inject_dup: bool = False):
            self.inject_dup = inject_dup
        def capabilities(self):
            return Capabilities(True, hardware="cpu", notes={"upstream": "meshoptimizer"})
        def pack(self, inp: Path, out: Path, params: dict):
            _write_tetra_glb(out, duplicate_face=self.inject_dup)
            return {"backend": self.id, "command": "gltfpack", "exit_code": 0,
                    "wall_seconds": 0.05, "stderr_tail": "", "output": str(out), "produced": True}

    t1 = Task.create(tmp_path, name="pack-ok")
    _write_tetra_glb(t1.artifact("model.glb"))
    monkeypatch.setattr(registry, "get", lambda bid: _FakeGltfpack(inject_dup=False))
    res = engine.pack(t1, {"quantize": False})
    assert res["status"] == "pass" and (t1.artifact("model-packed.glb")).is_file()
    assert res["report"]["topology_regressions"] == []

    from openfigura.core.ops import mesh
    for key, before in (("joint_count", 19), ("animation_clips", ["Walk"]), ("has_skinning", True)):
        animated = Task.create(tmp_path, name="motion-" + key.replace("_", "-"))
        _write_tetra_glb(animated.artifact("model.glb"))
        inspect = mesh.inspect_glb
        with monkeypatch.context() as patch:
            def report(path):
                result = inspect(path)
                if path.name == "model.glb":
                    result[key] = before
                return result
            patch.setattr(mesh, "inspect_glb", report)
            with pytest.raises(RuntimeError, match=key):
                engine.pack(animated, {"allow_topology_regression": True})
        assert not animated.artifact("model-packed.glb").exists()

    # Regression guard refuses when duplicate faces increase and allow_topology_regression=False
    t2 = Task.create(tmp_path, name="pack-regress")
    _write_tetra_glb(t2.artifact("model.glb"))
    monkeypatch.setattr(registry, "get", lambda bid: _FakeGltfpack(inject_dup=True))
    with pytest.raises(RuntimeError, match="topology regression"):
        engine.pack(t2, {"simplify_ratio": 0.5})
    assert not t2.artifact("model-packed.glb").exists()

    # Explicit opt-in allows it while recording the regression honestly in the report
    t3 = Task.create(tmp_path, name="pack-allow")
    _write_tetra_glb(t3.artifact("model.glb"))
    res3 = engine.pack(t3, {"simplify_ratio": 0.5, "allow_topology_regression": True})
    assert res3["status"] == "pass"
    assert len(res3["report"]["topology_regressions"]) >= 1


# -------------------- Instant Meshes --------------------

def test_instant_meshes_glb_obj_roundtrip_and_mesh_engine(tmp_path, monkeypatch):
    src = tmp_path / "tetra.glb"
    _write_tetra_glb(src)
    obj = tmp_path / "tetra.obj"
    v_cnt, t_cnt = glb_to_obj(src, obj)
    assert v_cnt == 4 and t_cnt == 4

    # Quad + triangle OBJ -> valid GLB
    quad_obj = tmp_path / "quad.obj"
    quad_obj.write_text(
        "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0.5 0.5 1\n"
        "f 1 2 3 4\nf 1 2 5\n",
        encoding="utf-8",
    )
    out_glb = tmp_path / "quad.glb"
    counts = obj_to_glb(quad_obj, out_glb)
    assert counts["quad_faces"] == 1 and counts["triangle_faces"] == 1 and counts["output_triangles"] == 3
    rep = inspect_glb(out_glb)
    assert rep["ok"] is True and rep["triangles"] == 3

    # Instant Meshes wired via engine.mesh(..., backend='instant-meshes', use_case='game')
    seen = {}
    class _FakeIM:
        id = "instant-meshes"
        kind = "postprocess"
        def capabilities(self):
            return Capabilities(True, hardware="cpu", notes={"upstream": "instant-meshes"})
        def process(self, inp: Path, out: Path, op: str, params: dict):
            seen["op"] = op
            seen["params"] = params
            _write_tetra_glb(out)
            rp = out.with_suffix(".mesh-report.json")
            report = {"operation": op, "target_faces": params["target_faces"], "quad_fraction": 0.9}
            rp.write_text(json.dumps(report), encoding="utf-8")
            return {"backend": self.id, "command": "instant-meshes", "exit_code": 0,
                    "wall_seconds": 0.1, "stderr_tail": "", "report": report, "report_path": str(rp)}

    task = Task.create(tmp_path, name="im-task")
    _write_tetra_glb(task.artifact("model.glb"))
    monkeypatch.setattr(registry, "get", lambda bid: _FakeIM())
    res = engine.mesh(task, "retopo", artifact="model.glb", use_case="game", backend="instant-meshes")
    assert res["status"] == "pass"
    assert seen["op"] == "retopo" and seen["params"]["target_faces"] == 20000
    assert res["backend"] == "instant-meshes"


# -------------------- Manifold (3D Print Watertight + Split) --------------------

def test_manifold_unavailable_and_print_prep_watertight_and_split(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFIGURA_MANIFOLD_PYTHON", "")
    mb = ManifoldBackend()
    assert not mb.capabilities().available

    class _FakeManifold:
        id = "manifold"
        kind = "postprocess"
        def capabilities(self):
            return Capabilities(True, hardware="cpu", notes={"upstream": "manifold3d"})
        def run_op(self, inp: Path, op: str, out_dir: Path, stem: str, report_path: Path, params: dict):
            if op == "watertight":
                out = out_dir / f"{stem}-watertight.glb"
                _write_tetra_glb(out)
                rep = {"backend": "manifold", "operation": "watertight", "watertight_solid": True, "vertices": 4, "triangles": 4}
            else:
                p1 = out_dir / f"{stem}-part-01.glb"
                p2 = out_dir / f"{stem}-part-02.glb"
                _write_tetra_glb(p1)
                _write_tetra_glb(p2)
                rep = {
                    "backend": "manifold", "operation": "split", "watertight_solid": True,
                    "split_plane": {"axis": "y", "normal": [0, 1, 0], "offset_scene": 0.5},
                    "part_count": 2,
                    "parts": [{"index": 1, "file": p1.name}, {"index": 2, "file": p2.name}],
                    "assembly_note": "Cut along Y=0.5",
                }
            report_path.write_text(json.dumps(rep), encoding="utf-8")
            return {"backend": "manifold", "command": "python manifold_worker.py",
                    "exit_code": 0, "wall_seconds": 0.05, "stderr_tail": "",
                    "report": rep, "report_path": str(report_path)}

    monkeypatch.setattr(registry, "get", lambda bid: _FakeManifold())
    t1 = Task.create(tmp_path, name="mp-wt")
    _write_tetra_glb(t1.artifact("model.glb"))
    res_wt = engine.print_prep(t1, "watertight", {"unit_scale_mm": 100.0})
    assert res_wt["status"] == "pass"
    assert res_wt["after_printability"]["ok"] is True
    assert t1.artifact("model-watertight.glb").is_file()

    t2 = Task.create(tmp_path, name="mp-split")
    _write_tetra_glb(t2.artifact("model.glb"))
    res_sp = engine.print_prep(t2, "split", {"axis": "y", "offset": 0.5})
    assert res_sp["status"] == "pass" and res_sp["part_count"] == 2
    assert len(res_sp["part_hashes"]) == 2
    assert t2.artifact("model-part-01.glb").is_file() and t2.artifact("model-part-02.glb").is_file()


# -------------------- TripoSG & Hi3DGen --------------------

def test_triposg_and_hi3dgen_discovery_commands_and_normal_evidence(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENFIGURA_TRIPOSG_HOME", raising=False)
    monkeypatch.delenv("OPENFIGURA_TRIPOSG_PYTHON", raising=False)
    assert not TripoSGBackend().capabilities().available

    monkeypatch.delenv("OPENFIGURA_HI3DGEN_HOME", raising=False)
    monkeypatch.delenv("OPENFIGURA_HI3DGEN_PYTHON", raising=False)
    hi = Hi3DGenBackend()
    assert not hi.capabilities().available
    assert hi.capabilities().notes["normal_bridging"] == "true"

    repo = tmp_path / "TripoSG"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "inference_triposg.py").write_text("# fake", encoding="utf-8")
    py = tmp_path / "python"
    py.write_text("# fake", encoding="utf-8")
    monkeypatch.setenv("OPENFIGURA_TRIPOSG_HOME", str(repo))
    monkeypatch.setenv("OPENFIGURA_TRIPOSG_PYTHON", str(py))
    cmd = TripoSGBackend().build_command(tmp_path / "in.png", tmp_path / "out.glb",
                                         {"steps": 30, "guidance_scale": 6.5, "faces": 20000})
    assert "scripts.inference_triposg" in cmd
    assert "--num-inference-steps" in cmd and "30" in cmd
    assert "--guidance-scale" in cmd and "6.5" in cmd
    assert "--faces" in cmd and "20000" in cmd

    # Verify Hi3DGen normal map intermediate is hashed by engine.generate()
    class _FakeHi3DGen:
        id = "hi3dgen"
        kind = "generate"
        def capabilities(self):
            return Capabilities(True, hardware="cuda", notes={"facing": "+Y", "normal_bridging": "true"})
        def generate(self, inp: Path, out: Path, params: dict | None = None):
            _write_tetra_glb(out)
            normal_png = out.with_name(out.stem + "_normal.png")
            _write_png(normal_png, 32, 32)
            return {"backend": self.id, "command": "hi3dgen_worker", "exit_code": 0,
                    "wall_seconds": 0.1, "stderr_tail": "", "artifact": str(out),
                    "normal_map": str(normal_png), "produced": True}

    task = Task.create(tmp_path, name="hi3d-run")
    img = tmp_path / "ref.png"
    _write_png(img, 512, 512)
    task.stage_input(img)
    monkeypatch.setattr(registry, "get", lambda bid: _FakeHi3DGen())
    gen_res = engine.generate(task, "hi3dgen", {"seed": 7})
    assert gen_res["status"] == "pass"
    assert "model_normal.png" in gen_res["intermediate_hashes"]


def test_hunyuan3d_discovery_and_notes(monkeypatch):
    from openfigura.backends.hunyuan3d import Hunyuan3DBackend
    monkeypatch.delenv("OPENFIGURA_HUNYUAN3D_HOME", raising=False)
    monkeypatch.delenv("OPENFIGURA_HUNYUAN3D_PYTHON", raising=False)
    hy = Hunyuan3DBackend()
    caps = hy.capabilities()
    assert not caps.available
    assert caps.notes["facing"] == "+Y"
    assert "Hunyuan3D" in caps.notes["upstream"]
    assert "pbr_paint" in caps.notes
