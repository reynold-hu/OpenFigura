import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")


def test_separated_shoe_weights_follow_component_not_midline():
    from openfigura.backends.character_finish import shoes

    v = np.array(
        [
            [-0.1, 0.01, 0],
            [-0.01, 0.02, 0],
            [0.001, 0.04, 0],
            [0.02, 0.01, 0],
            [0.11, 0.01, 0],
            [0.05, 0.03, 0.02],
        ]
    )
    w = np.zeros((6, 19))
    w[:, [10, 17]] = 0.5
    shoes(v, np.array([[0, 1, 2], [3, 4, 5]]), w, 0.2)
    assert np.all(w[:3, 10] == 1)
    assert np.all(w[3:, 17] == 1)


def test_closed_mesh_rejects_overused_edges():
    from openfigura.backends.character_finish import defects

    faces = np.array([[0, 1, 2], [0, 3, 1], [1, 3, 2], [0, 2, 3]])
    assert not any(defects(faces).values())
    assert defects(np.vstack((faces, faces[0])))["overused_edges"] == 3
    assert defects(faces[:-1])["open_edges"] == 3


def test_no_eyes_no_guess():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import eye_pair

    with pytest.raises(ValueError):
        eye_pair(np.full((1024, 1024, 3), 180, dtype="u1"))


def test_closed_lid_margins_follow_same_globe():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import _globe, _lid
    from openfigura.backends.character_finish import defects

    for stylized in (False, True):
        radius = 1.92 if stylized else 1.64
        h = 1.046 if stylized else 0.345
        globe, _n, _, faces = _globe(radius, 0.48, stylized)
        assert not any(defects(np.array(faces)).values())
        assert np.allclose(np.linalg.norm(globe, axis=1), radius)
        for closure in (0, 0.5, 1):
            top, bottom = [
                _lid(radius, 1, h, [200, 158, 124], upper, stylized, closure)[0][:65]
                for upper in (True, False)
            ]
            assert np.all(np.linalg.norm(top, axis=1) >= radius)
            assert np.all(np.linalg.norm(bottom, axis=1) >= radius)
            if closure == 1:
                assert np.allclose(top, bottom)
            else:
                assert top[32, 1] > bottom[32, 1]


def test_strain_limits_preserve_normalized_weights():
    pytest.importorskip("numba")
    from openfigura.backends.skin_limits import limit_strain

    v = np.array([[0, 0, 0], [0.02, 0, 0], [0.02, 0.02, 0]], "f")
    t = np.array([[0, 1, 2], [2, 1, 0]])
    j = np.zeros((3, 4), "u1")
    j[0, 0] = 1
    w = np.zeros((3, 4), "f")
    w[:, 0] = 1
    frames = np.tile(np.eye(4, dtype="f")[:3], (3, 2, 1, 1))
    frames[1, 1, 0, 3] = -0.1
    assert limit_strain(v, t, j, w, frames) > 0
    assert np.allclose(w.sum(1), 1)
    assert w.min() >= 0
    v[:, 0] -= 0.1 * (w * (j == 1)).sum(1)
    assert np.linalg.norm(v[0] - v[1]) < 0.04


def test_character_gate_checks_eyes_and_frozen_labels_separately():
    from openfigura.core.ops.fullbody import rejection_reasons

    audit = {
        "samples": 121,
        "pairs": 11,
        "collision_frames": 0,
        "baseline_collision_frames": 1,
        "eye_collision_frames": 1,
        "peak_doubled_edges": 0,
    }
    topology = {"open_edges": 0, "overused_edges": 1, "collapsed_edges": 1}
    assert set(rejection_reasons(audit, topology, finish=True)) == {
        "baseline_intersections",
        "eye_intersections",
        "overused_edges",
        "collapsed_edges",
    }
    del audit["eye_collision_frames"]
    with pytest.raises(ValueError, match="Incomplete"):
        rejection_reasons(audit, topology, finish=True)


def test_orbit_preserves_depth_layers():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import sockets

    points = np.array([[0.0, 0.8, -0.1], [0.0, 0.8, -0.099], [0.2, 0.8, -0.1]])
    sockets(
        points,
        [
            {
                "center": [0.0, 0.8, -0.1],
                "half_width": 0.02,
                "half_height": 0.02,
                "stylized": True,
            }
        ],
    )
    assert points[1, 2] > points[0, 2] + 0.00001
    assert points[2, 2] == -0.1
