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
