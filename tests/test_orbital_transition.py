"""Reference projection and guards for supporting skin in orbital_surface."""

import importlib
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")


@pytest.fixture
def transition(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "tools/body_first"))
    return importlib.import_module("orbital_transition")


def fixture_data():
    m = 20
    theta = np.arange(2 * m) * np.pi / m
    rows = np.stack(
        [
            np.c_[
                np.cos(theta) * (1 + 0.16 * i),
                np.full(2 * m, 1.7),
                np.sin(theta) * (1.2 + 0.12 * i),
            ]
            for i in range(6)
        ]
    )
    pts = np.stack([rows] * 3).reshape(3, -1, 3)
    data = {"points": pts, "rings": [len(pts[0])], "m": m}
    eye = {
        "source_spacing": 95,
        "source_center": [45, 45],
        "source_half_width": 16,
        "source_half_height": 19,
        "source_box": [22, 18, 48, 47],
        "center": [1.0, 0, 0],
    }
    rgb = np.full((90, 90, 3), 200, np.uint8)
    rgb[19:26, 24:48] = 24
    return data, eye, rgb


def test_project_lash_only_on_upper_outer_rows(transition):
    a, e, rgb = fixture_data()
    ink, lash = transition.reference_layers(rgb, e, a, a["points"])
    assert len(lash) == 240 and np.max(lash) > 0.15 and not ink.any()
    assert not lash[:40].any()
    assert not lash.reshape(6, 40)[:, 21:].any()
    assert not lash[a["points"][0, :, 0] < 0].any()
    rgb[:] = 200
    with pytest.raises(ValueError, match="reference"):
        transition.reference_layers(rgb, e, a, a["points"])


def test_reject_bad_layer_or_crop(transition):
    a, e, rgb = fixture_data()
    with pytest.raises(ValueError, match="rows"):
        transition.reference_layers(rgb, e, a, a["points"][:, :3])
    e["source_box"] = [-4, 5, 40, 40]
    with pytest.raises(ValueError, match="outside"):
        transition.reference_layers(rgb, e, a, a["points"])


def test_source_microcontrast_preserves_flat_skin_and_excludes_pupil(transition):
    _, e, rgb = fixture_data()
    e["source_half_height"] = 5
    rgb[:] = 210
    points = np.array([[0, 1, 0], [0, 1, -1.0], [0, 1, 1.0]])
    assert np.allclose(transition.detail(rgb, e, points), 0)
    for y in [29, 45, 61]:
        rgb[y, :, :] = 128
    delta = transition.detail(rgb, e, points)
    assert delta[0] == delta[2] == 0 and delta[1] < 0


def test_span_guard_rejects_large_change(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "tools/body_first"))
    tool = importlib.import_module("orbital_surface")
    a, _, _ = fixture_data()
    candidate = a["points"].copy()
    candidate[0, :, 0] *= 0.96
    with pytest.raises(ValueError, match="drift"):
        tool.aperture_ratio(candidate, a)


def test_reference_record_cannot_be_substituted(tmp_path, monkeypatch):
    import json

    pytest.importorskip("PIL")
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "tools" / "body_first"))
    tool = importlib.import_module("orbital_surface")
    for name in ("L.npz", "R.npz", "L.json", "R.json", "motion.blend"):
        (tmp_path / name).write_bytes(b"sample")
    sha = tool.sha(tmp_path / "motion.blend")
    (tmp_path / "manifest.json").write_text(
        json.dumps({"source": "original", "blend": sha, "eye_reference": sha})
    )
    meta = tmp_path / "source.json"
    meta.write_text(
        json.dumps({"motion_sha256": "unrelated", "eye_reference_sha256": sha})
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "orbital_surface",
            str(tmp_path),
            str(tmp_path / "out"),
            "--reference",
            str(meta),
            str(tmp_path / "motion.blend"),
        ],
    )
    with pytest.raises(ValueError, match="does not match"):
        tool.main()
    assert not (tmp_path / "out").exists()
