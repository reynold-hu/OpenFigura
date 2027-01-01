"""Keep the connected-lid tool specific to a verified source-mode run."""

import json
import runpy
from pathlib import Path

import pytest

pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("cv2")
pytest.importorskip("numba")
tool = runpy.run_path(
    str(Path(__file__).parents[1] / "tools/body_first/orbital_retopology.py")
)


def test_cycle_preserves_winding():
    assert tool["cycle"]([3, 0, 8, 2], [2, 3, 0, 8]) == [3, 2, 8, 0]


@pytest.mark.parametrize(
    "left,right",
    [
        ([1, 2], [2, 1]),
        ([0, 1, 2], [1, 2, 3]),
        ([1, 2, 1], [2, 1, 1]),
        ([1, 2, 3, 4], [2, 1, 4, 3]),
    ],
)
def test_reject_ambiguous_cut(left, right):
    with pytest.raises(ValueError):
        tool["cycle"](left, right)


def test_pair_is_anchored_to_task_and_both_files(tmp_path):
    task = tmp_path / "source"
    src = task / "diagnostics" / "run"
    src.mkdir(parents=True)
    record = tmp_path / "record.json"
    meta = {
        "status": "needs_review",
        "directory": "diagnostics/run",
        "finish": {"eye_mode": "source"},
    }
    for k, field in [("motion", "motion_sha256"), ("base", "baseline_sha256")]:
        path = src / (k + ".glb")
        path.write_bytes(k.encode())
        meta[field] = tool["digest"](path)
    record.write_text(json.dumps(meta))
    assert tool["inputs"](task, record) == (src, meta)
    for bad in [
        {"status": "rejected"},
        {"finish": {"eye_mode": "preserve"}},
        {"directory": ".."},
        {"motion_sha256": "wrong"},
        {"baseline_sha256": "wrong"},
    ]:
        record.write_text(json.dumps(meta | bad))
        with pytest.raises(ValueError):
            tool["inputs"](task, record)


def test_visible_loop_handles_a_buried_tunnel_and_rejects_double_face():
    import numpy as np

    xy = np.array([(1, 0), (0, -1), (-1, 0), (0, 1), (3, 0), (2, -1), (2, 1)])
    left, right = tool["front_loop"](np.arange(7), [1, 2, 3, 0, 5, 6, 4], xy)
    assert list(left) == [0, 1, 2, 3] and list(right) == [1, 2, 3, 0]
    with pytest.raises(ValueError):
        tool["front_loop"](
            np.arange(8), [1, 2, 3, 0, 5, 6, 7, 4], np.vstack([xy[:4]] * 2)
        )


def test_crease_transfer_uses_source_skin_and_not_the_pupil():
    import numpy as np

    e = {
        "source_center": [50, 50],
        "source_half_width": 10,
        "half_height": 0.4,
        "half_width": 1,
        "center": [-1, 0, 1],
    }
    points = np.array(
        [(0, 0, 0), (0, -0.85, 0), (-1.5, -0.1, 0), (1.5, 0, 0), (0, 1, 0)], float
    )
    creases = np.full((101, 101), 0.25, "f")
    gain = tool["source_detail"](e, points, creases)
    assert (gain[[0, 3, 4]] == 0).all() and (gain[[1, 2]] > 0).all()
    creases[:] = 0
    assert not tool["source_detail"](e, points, creases).any()


def test_stretch_solver_keeps_open_lid_and_contact_line_fixed():
    import numpy as np

    original = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
    poses = np.stack([original] * 3)
    poses[2, 2:, 1] = 3
    poses[1, 2:, 1] = 2
    runpy.run_path(
        str(Path(__file__).parents[1] / "tools/body_first/orbital_strain.py")
    )["relax"](poses, np.array([[0, 1, 2], [1, 3, 2]]), 1, np.empty((0, 3)))
    np.testing.assert_array_equal(poses[0], original)
    for pose in poses:
        np.testing.assert_array_equal(pose[:2], original[:2])
    assert poses[2, 2:, 1].max() < 1.85
    np.testing.assert_allclose(poses[1], (poses[0] + poses[2]) / 2)
