import pytest

from openfigura.core import engine
from openfigura.core.ops.fullbody import blink_reference
from openfigura.core.task import Task, sha256_file


def test_surface_blink_requires_preserved_surface(tmp_path):
    task = Task.create(tmp_path)
    for value in (True, "false"):
        with pytest.raises(ValueError, match="surface_blink"):
            engine.fullbody(task, finish=True, surface_blink=value)
    with pytest.raises(ValueError, match="finish"):
        engine.fullbody(task, preserve_face=True, surface_blink=True)


def test_link_guarded_to_original(tmp_path):
    task = Task.create(tmp_path)
    source = task.root / "input" / "original.png"
    source.write_bytes(b"test")
    parent = task.artifact("model.glb")
    parent.write_bytes(b"base")
    task.record("input", {"file": "input/original.png", "sha256": sha256_file(source)})
    task.record(
        "generate",
        {
            "status": "pass",
            "input_sha256": sha256_file(source),
            "output_sha256": sha256_file(parent),
        },
    )
    record = {
        "status": "pass",
        "tone": "guarded",
        "input_sha256": sha256_file(parent),
        "output_sha256": "refined",
        "geometry_unchanged": True,
    }
    task.record("refine_texture", record.copy())
    with pytest.raises(ValueError, match="linked"):
        blink_reference(task, "refined")
    task.record("refine_texture", {**record, "non_basecolor_buffers_identical": True})
    assert blink_reference(task, "refined") == source
    parent.write_bytes(b"other")
    with pytest.raises(ValueError, match="linked"):
        blink_reference(task, "refined")


def blink_module():
    pytest.importorskip("cv2")
    pytest.importorskip("scipy")
    pytest.importorskip("PIL")
    from openfigura.backends import surface_blink

    return surface_blink


def test_blink_keeps_control_vertices_and_uv_duplicates():
    blink = blink_module()
    np = pytest.importorskip("numpy")
    eye = {
        "center": [0.1, 0.8, -0.1],
        "half_width": 0.03,
        "half_height": 0.02,
        "stylized": True,
    }
    anchors = [eye, {**eye, "center": [-0.1, 0.8, -0.1]}]
    points = np.array(
        [
            [0.1, 0.81, -0.1],
            [0.1, 0.79, -0.1],
            [0.12, 0.78, -0.1],
            [0.1, 0.81, -0.1],
            [0, 0.23, 0],
            [-0.1, 0.81, -0.1],
            [-0.1, 0.79, -0.1],
        ],
        dtype="f",
    )
    faces = np.array([[0, 1, 2], [3, 2, 4], [5, 6, 4]])
    delta = blink.motion(points, anchors, faces)
    assert np.isfinite(delta).all()
    assert not delta[:, [0, 2]].any()
    assert not delta[4].any()
    assert np.array_equal(delta[0], delta[3])
    assert delta[0, 1] < 0 < delta[1, 1]
    with pytest.raises(ValueError):
        blink.motion(points, anchors[:1], faces)


def test_morph_is_append_only_and_restores_every_cycle():
    blink = blink_module()
    np = pytest.importorskip("numpy")
    doc = {
        "meshes": [{"primitives": [{}]}],
        "animations": [{"channels": [], "samplers": [{"input": 7}]}],
        "bufferViews": [],
        "accessors": [],
        "buffers": [{"byteLength": 4}],
    }
    blob = bytearray(b"base")
    blink.attach(doc, blob, np.array([[0, 0.25, 0], [0, -0.15, 0]]))
    assert blob[:4] == b"base"
    assert doc["meshes"][0]["weights"] == [0.0]
    sampler = doc["animations"][0]["samplers"][-1]
    assert sampler["input"] == 7
    stream = doc["bufferViews"][doc["accessors"][sampler["output"]]["bufferView"]]
    values = np.frombuffer(blob, "<f4", offset=stream["byteOffset"])
    assert len(values) == 121 and (values == 1).sum() == 9
    assert not values[[0, 21, 29, 61, 69, 96, 104, 120]].any()
    with pytest.raises(ValueError):
        blink.attach(doc, blob, np.zeros((2, 3)))
