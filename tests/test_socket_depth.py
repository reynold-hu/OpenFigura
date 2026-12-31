import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("numba")
pytest.importorskip("cv2")


def test_projection_preserves_winding_and_pinned_vertices():
    from openfigura.backends.socket_depth import limit_depth

    xyz = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.01, 1.0]])
    tri = np.array([[0, 1, 2]])
    request = np.array([0.0, 0.0, -3.0])
    result = limit_depth(xyz, tri, request)
    assert -0.6 < result[2] < 0
    assert not result[:2].any()
    assert request[2] == -3


def test_depth_projection_respects_coincident_uv_splits():
    from openfigura.backends.socket_depth import limit_depth

    xyz = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 0.01, 1.0],
            [0.0, 0.01, 1.0],
            [0.0, 1.0, 0.0],
        ]
    )
    tri = np.array([[0, 1, 2], [0, 3, 4]])
    result = limit_depth(xyz, tri, np.array([0.0, 0.0, -3.0, -3.0, 0.0]))
    assert result[2] == result[3]
    assert result[2] > -0.6


def test_reject_invalid_change_and_ignore_empty_support():
    from openfigura.backends.socket_depth import limit_depth

    xyz = np.eye(3)
    tri = np.array([[0, 1, 2]])
    assert not limit_depth(xyz, tri, np.zeros(3)).any()
    with pytest.raises(ValueError):
        limit_depth(xyz, tri, np.array([0.0, 0.0, np.nan]))


def test_area_gate_rejects_rotation_or_growth():
    from openfigura.backends.socket_depth import _safe

    tri = np.array([[0, 1, 2]])
    xyz = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.01, 1.0]])
    assert _safe(xyz, xyz, tri)
    for z in [-0.3, 0.1, 3.0, np.nan]:
        changed = xyz.copy()
        changed[2, 2] = z
        assert not _safe(xyz, changed, tri)


def test_missing_depth_gives_no_support_and_never_moves_the_aperture():
    from openfigura.backends.socket_depth import _displacement

    points = np.array([[0.0, 0.0, 0.2], [0.0, 1.0, 0.3], [0.0, 1.0, 4.0]])
    eye = {"center": [-0.5, 0.4, 0.1], "recess": 0.5}
    field = _displacement(np.full((321, 321), np.nan), eye)
    assert not field(points).any()
    field = _displacement(np.zeros((321, 321)), eye)
    result = field(points)
    assert result[0] == result[2] == 0
    assert result[1] < 0


def test_failed_lid_gate_keeps_original_face_and_lids(monkeypatch):
    from openfigura.backends import socket_depth as depth

    xyz = np.array([[0.0, 1.0, 0.24], [0.2, 1.0, 0.21], [0.0, 1.3, 0.1]])
    original = xyz.copy()
    tri = np.array([[0, 1, 2]])
    eye = {
        "center": [-0.1, 0.0, 0.0],
        "recess": 0.0,
        "half_width": 1.0,
        "_depth": np.zeros((321, 321)),
    }
    lids = [
        [(xyz.copy() - [0, 1, 0], None, None, tri) for _ in range(3)] for _ in range(2)
    ]
    checks = iter([True, True, True, True, False])
    monkeypatch.setattr(depth, "_safe", lambda *_: next(checks))
    assert not depth.ease(xyz, tri, eye, lids, 1.53, np.array([0.0, 0.0, 1.5]))
    np.testing.assert_array_equal(xyz, original)
    for lid in lids:
        for pos, *_ in lid:
            np.testing.assert_array_equal(pos, original - [0, 1, 0])


def test_projection_limits_extreme_edge_extension():
    from openfigura.backends.socket_depth import limit_depth

    xyz = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    tri = np.array([[0, 1, 2]])
    dz = limit_depth(xyz, tri, np.array([0.0, 100.0, -100.0]))
    result = xyz.copy()
    result[:, 2] += dz

    def lengths(points):
        return np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1)

    assert np.max(lengths(result) / lengths(xyz)) < 1.86


def test_guard_uses_each_measured_margin_and_preserves_the_open_eye():
    from openfigura.backends.socket_depth import aperture_weight

    upper = np.zeros((97, 3))
    lower = np.zeros((97, 3))
    upper[:, 1] = 0.6
    upper[48, 1] = 0.8
    lower[:, 1] = -0.4
    lids = [[(upper,)], [(lower,)]]
    y = np.array([-1.0, -0.42, 0.0, 0.78, 0.82, 1.2])
    expected = [1, 0, 0, 0, 0, 1]
    np.testing.assert_allclose(aperture_weight(y, lids, 1.0), expected)
    np.testing.assert_allclose(
        aperture_weight(y, [[(upper * 2,)], [(lower * 2,)]], 2.0), expected
    )


@pytest.mark.parametrize("sign", [-1, 1])
def test_inner_corner_guard_oblique_and_mirrored(sign):
    from openfigura.backends.socket_depth import _corner_weight

    x = np.linspace(-1, 1, 97)
    upper = np.column_stack((x, np.full(97, 0.4), x * 0))
    lower = upper * [1, -1, 1]
    offset = np.array([0.0, 0.0, 1.5])
    points = np.array(
        [[0.99 * sign, 0, 1.5], [1.5 * sign, 0, 1.5], [1.5 * sign, 0, 0.5]]
    )
    lids = [[(upper,)], [(lower,)]]
    assert _corner_weight(points, lids, 1.0, offset, sign).tolist() == [0, 1, 0]
    assert not _corner_weight(points, lids[:1] * 2, 1.0, offset, sign).any()


def test_medial_support_stays_local():
    from openfigura.backends.socket_depth import _medial_field

    points = np.array([[-1, 0, 0.4], [0, 0, 0.4], [1, 0, 0.4], [1, 0, 3]])
    depth = np.zeros((321, 321))
    sample = _medial_field(depth, 1)(points)
    assert sample[2] < 0
    assert not sample[[0, 1, 3]].any()
    depth.fill(np.nan)
    assert not _medial_field(depth, 1)(points).any()


def test_failed_wing_projection_never_commits(monkeypatch):
    from openfigura.backends import socket_depth as d

    eye = {"center": [0.01, 0, 0], "half_width": 1.0, "half_height": 0.85}
    v = np.array([[1.1, 0.2, 0.0], [1.6, 0.2, 0.0], [1.5, 0.55, 0.0]])
    orig = v.copy()
    tri = np.array([[0, 1, 2]])
    monkeypatch.setattr(d, "_safe", lambda *args: False)
    assert not d.ease_wing(v, tri, eye)
    np.testing.assert_array_equal(v, orig)
