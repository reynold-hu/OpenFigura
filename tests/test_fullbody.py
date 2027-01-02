import json

import pytest

from openfigura.core import engine
from openfigura.core.task import Task


def test_fullbody_input_paths(tmp_path):
    task = Task.create(tmp_path)
    for invalid in ("outside/scan.glb", "..\\model.glb", "wrong.blend", "absent.glb"):
        with pytest.raises(ValueError):
            engine.fullbody(task, invalid)


def test_bad_scan_records_failure(tmp_path):
    task = Task.create(tmp_path)
    task.artifact("model.glb").write_bytes(b"broken")
    result = engine.fullbody(task)
    assert result["status"] == "fail"
    assert task.artifact("model.glb").read_bytes() == b"broken"
    assert Task.open(task.root).entries[-1]["step"] == "fullbody"


def test_fullbody_motion_streams(tmp_path):
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends import fullbody as fb
    import struct

    # Two different neck valleys exercise dimension-driven joint placement.
    for h in (0.63, 0.82):
        y = np.linspace(0, 1, 201)
        angle = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        radius = np.interp(
            y,
            [0, 0.1, 0.4, 0.5, h, 0.92, 1],
            [0.097, 0.097, 0.22, 0.218, 0.045, 0.185, 0.09],
        )
        x = radius[:, None] * np.cos(angle)
        z = 0.065 * np.sin(angle) + np.zeros_like(x)
        p = (
            np.stack((x, y[:, None] + np.zeros_like(x), z), axis=2)
            .reshape(-1, 3)
            .astype("<f4")
        )
        profile = fb.measure(p)
        assert abs(profile["neck"] - h) < 0.01
        names, parents, pivots = fb.skeleton(profile)
        assert len(names) == len(parents) == len(pivots) == 19
        assert all(j < i for i, j in enumerate(parents))
        assert np.isfinite(pivots).all()
    src = tmp_path / "test.glb"
    out = tmp_path / "motion.glb"
    faces = []
    for i in range(200):
        for j in range(48):
            a, b = i * 48 + j, i * 48 + (j + 1) % 48
            faces.extend([a, b, a + 48, b, b + 48, a + 48])
    raw = bytearray()
    doc = dict(
        asset={"version": "2.0"},
        buffers=[],
        bufferViews=[],
        accessors=[],
        nodes=[{"mesh": 0}],
        scenes=[{"nodes": [0]}],
        meshes=[
            {
                "primitives": [
                    dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3)
                ]
            }
        ],
    )
    for arr, kind in [
        (p, "VEC3"),
        (np.ones_like(p), "VEC3"),
        (p[:, :2], "VEC2"),
        (np.array(faces, "<u4"), "SCALAR"),
    ]:
        doc["accessors"].append(
            dict(
                type=kind,
                componentType=5125 if kind == "SCALAR" else 5126,
                count=len(arr),
                bufferView=len(doc["bufferViews"]),
            )
        )
        doc["bufferViews"].append(
            dict(buffer=0, byteOffset=len(raw), byteLength=arr.nbytes)
        )
        raw.extend(arr.tobytes())
    doc["buffers"].append(dict(byteLength=len(raw)))
    meta = json.dumps(doc).encode()
    meta += b" " * (-len(meta) % 4)
    src.write_bytes(
        struct.pack(
            "<4sIII4s", b"glTF", 2, 28 + len(meta) + len(raw), len(meta), b"JSON"
        )
        + meta
        + struct.pack("<I4s", len(raw), b"BIN\0")
        + raw
    )
    result = fb.run(src, out)
    saved, data = fb.load(out)
    assert data[: len(raw)] == raw
    attrs = saved["meshes"][0]["primitives"][0]["attributes"]
    def stream(name, dtype):
        acc = saved["accessors"][attrs[name]]
        view = saved["bufferViews"][acc["bufferView"]]
        return np.frombuffer(data, dtype, acc["count"] * 4, view["byteOffset"])
    assert not stream("JOINTS_0", "u1")[stream("WEIGHTS_0", "<f4") == 0].any()
    assert result["bones"] == 19
    for sampler in saved["animations"][0]["samplers"]:
        assert saved["accessors"][sampler["input"]]["count"] == 121
        assert saved["accessors"][sampler["output"]]["count"] == 121
    with pytest.raises(FileExistsError):
        fb.run(src, out)


def test_closed_seam_disjoint_weights():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends import fullbody as fb

    # Cut one face of a tetrahedron. The two resulting holes need separate
    # patches, with no bone weight interpolation across the seam.
    v = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0, 0]], dtype="f")
    triangles = np.array([[0, 1, 2], [0, 3, 1], [1, 3, 2], [2, 3, 0]])
    mask = np.array([True, False, False, False])
    ids = np.array([4, 5, 6, 3])
    loops = fb.cut_loops(v, triangles, mask, ids, 1)
    assert len(loops) == 1
    rest = np.vstack((v, v[:3]))
    joints = np.zeros((7, 4), "u1")
    joints[4:, 0] = 1
    weights = np.zeros((7, 4), "f")
    weights[:, 0] = 1
    cut = triangles.copy()
    cut[mask] = ids[cut[mask]]
    assert fb.topology(rest, cut, joints, weights)["open_edges"] == 6
    added, extra, j, w = fb.close_panels(loops, rest, joints, weights)
    assert np.allclose(w.sum(1), 1)
    assert all(len(set(j[t, 0])) == 1 for t in added)
    coords = []
    for a, b, t, delta in extra:
        pt = rest[a] * (1 - t) + rest[b] * t
        pt[0] += delta
        coords.append(pt)
    mesh = np.vstack((rest, coords))
    assert fb.topology(mesh, np.vstack((cut, added)), j, w)["open_edges"] == 0


def test_fullbody_invalid_profile(tmp_path):
    task = Task.create(tmp_path)
    with pytest.raises(ValueError, match="profile"):
        engine.fullbody(task, profile="unsupported")


def test_armor_profile_requires_limb_evidence():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends import fullbody as fb

    x, y = np.meshgrid(np.linspace(-0.23, 0.23, 200), np.linspace(0, 1, 400))
    solid = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    with pytest.raises(ValueError, match="gap"):
        fb.armor_measure(solid)


def test_armor_two_leg_distances_and_weights():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends import fullbody as fb

    # Synthetic separated legs and arms, torso and neck. Deliberately
    # different proportions from the two measured scans.
    points = []
    tris = []
    for cx, lo, hi, rx in [
        (0, 0.5, 0.86, 0.09),
        (0, 0.85, 1, 0.052),
        (-0.12, 0, 0.55, 0.045),
        (0.12, 0, 0.55, 0.045),
        (-0.225, 0.43, 0.82, 0.04),
        (0.225, 0.43, 0.82, 0.04),
    ]:
        start = len(points)
        for k, h in enumerate(np.linspace(lo, hi, 96)):
            for i in range(32):
                t = i * 2 * np.pi / 32
                points.append((cx + rx * np.cos(t), h, rx * np.sin(t)))
                a, b = start + 32 * k + i, start + 32 * k + (i + 1) % 32
                if k:
                    tris.extend([(a, b, a - 32), (b, b - 32, a - 32)])
    v = np.asarray(points)
    m = fb.armor_measure(v)
    ids, weights = fb.armor_skin(v, np.asarray(tris), m)
    assert np.isfinite(weights).all() and np.allclose(weights.sum(1), 1)
    assert ids.shape == (len(v), 4)
    for side, bone in [(-1, 10), (1, 17)]:
        assert np.any((ids[(side * v[:, 0] > 0) & (v[:, 1] < 0.025), 0] == bone))


def test_fullbody_diagnostic_gate():
    from openfigura.core.ops.fullbody import rejection_reasons

    audit = dict(samples=121, pairs=11, collision_frames=0, peak_doubled_edges=0)
    assert rejection_reasons(audit, dict(open_edges=0)) == []
    assert rejection_reasons(audit, dict(open_edges=1)) == ["open_edges"]
    audit.update(collision_frames=1, peak_doubled_edges=2)
    assert rejection_reasons(audit, dict(open_edges=0)) == ["intersections", "stretch"]
    for updates in [dict(samples=120), dict(pairs=10)]:
        with pytest.raises(ValueError, match="Incomplete"):
            rejection_reasons(audit | updates, dict(open_edges=0))


def test_obscured_hands_ignore_projected_skirt_but_reject_fusion():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from scipy.sparse import coo_matrix
    from openfigura.backends.fullbody import distal_components

    # The hand and skirt coincide in front view. Only the elbow shell
    # should move the hand. A vertex bridge to the leg invalidates the cut.
    points = np.asarray(
        [
            [-0.22, 0.68, 0],
            [-0.22, 0.48, -0.05],
            [-0.22, 0.48, 0.04],
            [-0.2, 0.1, 0],
            [0.22, 0.68, 0],
            [0.22, 0.48, -0.05],
            [0.22, 0.48, 0.04],
            [0.2, 0.1, 0],
        ]
    )

    def split(edges):
        a, b = zip(*edges)
        graph = coo_matrix((np.ones(len(a)), (a, b)), shape=(8, 8)).tocsr()
        return distal_components(graph, points, 0.68, 0.8, [0.16, 0.17], [0.61, 0.73])

    edges = [(0, 1), (2, 3), (4, 5), (6, 7)]
    result = split(edges)
    assert np.flatnonzero(result[-1]).tolist() == [0, 1]
    assert np.flatnonzero(result[1]).tolist() == [4, 5]
    with pytest.raises(ValueError, match="fused"):
        split(edges + [(1, 2)])


@pytest.mark.parametrize("neck", [0.80, 0.86])
def test_jaw_below_neck_valley_follows_head_but_not_collar(neck):
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends.fullbody import jaw_support

    # A recessed throat, then a pronounced forward step at the chin.
    x, y = np.meshgrid(np.linspace(-0.08, 0.08, 81), np.linspace(0.89, 1.045, 156))
    z = np.where(y > 0.943, -0.132, -0.061)
    points = np.stack((x, y, z), axis=-1).reshape(-1, 3) * neck
    result = jaw_support(points, neck)
    assert result is not None
    assert result[(y.ravel() > 0.949) & (abs(x.ravel()) < 0.03)].min() > 0.999
    assert result[y.ravel() < 0.938].max() == 0
    assert jaw_support(points * [1, 1, 0], neck) is None


@pytest.mark.parametrize("key", ["preserve_face", "trim_support"])
def test_finish_switches_are_explicit(tmp_path, key):
    task = Task.create(tmp_path)
    with pytest.raises(ValueError, match=key):
        engine.fullbody(task, **{key: True})
    with pytest.raises(ValueError, match=key):
        engine.fullbody(task, finish=True, **{key: "false"})
    with pytest.raises(ValueError, match="humanoid"):
        engine.fullbody(task, profile="armor", finish=True, **{key: True})
    assert not (task.root / "diagnostics").exists()


def test_cli_finish_switches(tmp_path, monkeypatch, capsys):
    from openfigura import cli

    task = Task.create(tmp_path)
    monkeypatch.setattr(engine, "fullbody", lambda *args, **kwargs: kwargs)
    cli.main(
        ["fullbody", str(task.root), "--finish", "--preserve-face", "--trim-support"]
    )
    assert json.loads(capsys.readouterr().out) == {
        "finish": True,
        "preserve_face": True,
        "trim_support": True,
        "surface_blink": False,
    }


def test_preserve_skips_linked_eyes(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends import fullbody as solver
    from openfigura.core.ops import fullbody as op
    from openfigura.core.task import sha256_file

    task = Task.create(tmp_path)
    ref = task.root / "input" / "source.png"
    ref.write_bytes(b"source")
    model = task.artifact("model.glb")
    model.write_bytes(b"static")
    task.record("input", {"file": "input/source.png", "sha256": sha256_file(ref)})
    task.record(
        "generate",
        {
            "status": "pass",
            "input_sha256": sha256_file(ref),
            "output_sha256": sha256_file(model),
        },
    )
    ref.write_bytes(b"changed")
    monkeypatch.setattr(op.shutil, "which", lambda _: "blender")

    def stop(*args):
        raise ValueError("reached binder")

    monkeypatch.setattr(solver, "run", stop)
    assert "reference changed" in engine.fullbody(task, finish=True)["error"]
    result = engine.fullbody(task, finish=True, preserve_face=True)
    assert result["error"] == "reached binder"
    assert result["preserve_face"] and "eye_reference_sha256" not in result
    assert Task.open(task.root).entries[-1]["preserve_face"] is True
