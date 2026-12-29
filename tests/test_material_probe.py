import io
import json
import pytest
from openfigura.core import engine
from openfigura.core.glb_io import pack_glb
from openfigura.core.task import Task


def test_pbr_probe_reads_channels_without_inferring_physics(tmp_path):
    image = pytest.importorskip("PIL.Image")
    buf = io.BytesIO()
    image.new("RGB", (2, 2), (255, 100, 50)).save(buf, format="PNG")
    data = buf.getvalue()
    task = Task.create(tmp_path)
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(data)}],
        "bufferViews": [{"buffer": 0, "byteLength": len(data)}],
        "images": [{"bufferView": 0, "mimeType": "image/png"}],
        "textures": [{"source": 0}],
        "materials": [
            {
                "pbrMetallicRoughness": {
                    "metallicRoughnessTexture": {"index": 0},
                    "roughnessFactor": 0.5,
                    "metallicFactor": 0.25,
                }
            }
        ],
        "meshes": [{"primitives": [{"material": 0}]}],
    }
    task.artifact("model.glb").write_bytes(pack_glb(doc, data))
    r = engine.material_probe(task)
    assert r["physics"] == "unassigned" and r["vision"]["status"] == "not_requested"
    m = r["materials"][0]
    assert m["roughness"]["median"] == pytest.approx(50 / 255)
    assert m["metallic"]["median"] == pytest.approx(12.5 / 255)
    assert r["status"] == "needs_review"
    assert Task.open(task.root).entries[-1]["step"] == "material_probe"
    assert (
        json.loads((task.root / r["directory"] / "report.json").read_text())["materials"]
        == r["materials"]
    )
    doc["textures"][0]["source"] = -1
    task.artifact("model.glb").write_bytes(pack_glb(doc, data))
    assert engine.material_probe(task)["status"] == "fail"


def test_material_probe_refuses_outside_input(tmp_path):
    with pytest.raises(ValueError):
        engine.material_probe(Task.create(tmp_path), "../model.glb")


def test_dms_foreground_counts_exclude_background():
    np = pytest.importorskip("numpy")
    from openfigura.backends.material_dms import summarize

    labels = np.array([[2, 3], [4, 3]])
    result = summarize(labels, np.array([[0, 1], [1, 0]], bool), ["a", "b", "c", "d", "e"])
    assert result == {"d": 1, "e": 1}
    with pytest.raises(ValueError):
        summarize(labels, np.zeros_like(labels, bool), list("abcde"))


def test_view_summary_does_not_treat_area_as_confidence():
    from openfigura.core.ops.material import view_summary

    r = view_summary({"front": {"Metal": 80, "Wood": 20}, "side": {"Metal": 2, "Wood": 18}})
    assert r["dominant"] == {"front": "Metal", "side": "Wood"}
    assert r["different_dominant_labels"]
    assert r["foreground_fraction"]["side"]["Metal"] == 0.1
    assert r["physics"] == "unassigned"


def test_probe_missing_checkpoint_does_not_pretend_vision_ran(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENFIGURA_DMS_MODEL", raising=False)
    t = Task.create(tmp_path)
    t.artifact("model.glb").write_bytes(
        pack_glb({"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4}]}, bytes(4))
    )
    r = engine.material_probe(t, vision=True)
    assert r["vision"]["status"] == "unavailable"
    assert r["physics"] == "unassigned"


def test_even_atlas_median_averages_middle_values():
    image = pytest.importorskip("PIL.Image")
    from openfigura.core.ops.material import _stats

    channel = image.frombytes("L", (2, 1), bytes([0, 255]))
    assert _stats(channel, 0.6)["median"] == pytest.approx(0.3)
