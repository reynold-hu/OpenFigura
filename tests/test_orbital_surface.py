"""The offline surface stage may only publish a complete reviewed-by-audit clip."""

import importlib
import json
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")


@pytest.fixture
def tool(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "tools" / "body_first"))
    return importlib.import_module("orbital_surface")


def clip():
    return {
        side: {
            "frames": [
                {
                    "frame": i,
                    "closed": i in (23, 24, 25, 63, 64, 65, 98, 99, 100),
                    "stretch": 1.4,
                    "gap": 0.0,
                    "flips": 0,
                    "lid_globe": 0,
                    "lid_skin": 0,
                    "lid_cap": 0,
                    "lid_self": 0,
                    "cap_skin": 0,
                    "cap_self": 0,
                    "cap_globe": 0,
                    "skin_globe": 0,
                    "scan_self": 0,
                }
                for i in range(121)
            ]
        }
        for side in "LR"
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("stretch", 2.0001),
        ("stretch", float("nan")),
        ("gap", 1e-6),
        ("lid_skin", 1),
        ("lid_globe", 1),
        ("lid_self", 1),
        ("cap_self", 1),
        ("scan_self", 1),
        ("flips", 1),
        ("closed", False),
        ("frame", 42),
    ],
)
def test_guard(tool, field, value):
    report = clip()
    assert tool.accepted(report)
    report["R"]["frames"][98][field] = value
    assert not tool.accepted(report)


def test_requires_unmodified_scene(tool, monkeypatch, tmp_path):
    for name in ["motion.blend", "L.npz", "R.npz", "L.json", "R.json"]:
        (tmp_path / name).write_bytes(b"fixture")
    (tmp_path / "manifest.json").write_text(json.dumps({"blend": "bad digest"}))
    monkeypatch.setattr(
        sys, "argv", ["orbital_surface", str(tmp_path), str(tmp_path / "out")]
    )
    with pytest.raises(ValueError, match="changed"):
        tool.main()
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("height", [0.48, 1.13])
def test_stitch_and_corners_are_fixed(tool, monkeypatch, height):
    m = 24
    count = 2 * m
    theta = np.arange(count) * np.pi / m
    a = np.stack(
        [
            np.c_[
                np.cos(theta) * (1 + i * 0.13),
                np.full(count, 1.68),
                np.sin(theta) * (height + i * 0.16),
            ]
            for i in range(9)
        ]
    )
    pts = np.array([a.copy() for _ in range(3)])
    pts[1, 0, :, 2] *= 0.5
    pts[2, 0, :, 2] = 0.0
    pts[2, 0, m + 1 :] = pts[2, 0, m - 1 : 0 : -1]
    faces = []
    for row in range(8):
        for j in range(count):
            left = row * count + j
            right = row * count + (j + 1) % count
            faces.extend(
                ((left, right, left + count), (right, right + count, left + count))
            )
    data = {
        "points": pts.reshape(3, -1, 3),
        "m": m,
        "rings": np.array([6, 7, 8, 9]) * count,
        "radius": 1.5,
        "faces": np.asarray(faces),
    }
    monkeypatch.setattr(tool, "fair_depth", lambda d: d["points"].copy())
    before = pts.copy()
    result, ratios = tool.refine(data)
    np.testing.assert_array_equal(before, pts)
    np.testing.assert_array_equal(result[2, 1:m], result[2, 2 * m - 1 : m : -1])
    np.testing.assert_allclose(result[0, [0, m]], pts[0, 0, [0, m]])
    assert np.max(abs(ratios - 1)) <= 0.015
