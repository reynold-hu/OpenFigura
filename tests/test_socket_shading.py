"""A shared socket field must not move a vertex or recolour a lash."""

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("cv2")


def samples():
    y, x = (np.indices((321, 321)) - 160) / 80
    rgb = np.full((*x.shape, 3), [150, 93, 63], float)
    normal = np.stack((x * 0.15, -y * 0.1, -np.ones_like(x)), axis=-1)
    return x, y, rgb, normal


def test_needs_skin_around_the_opening():
    from openfigura.backends.socket_shading import fit

    x, _y, rgb, normal = samples()
    depth = x * 0.3
    rgb[x < 0] = 0
    assert fit(depth, rgb, normal, [150, 93, 63]) is None
    rgb[:] = [150, 93, 63]
    depth[:] = np.nan
    assert fit(depth, rgb, normal, [150, 93, 63]) is None


def test_crease_and_iris_cannot_drive_the_field():
    from openfigura.backends.socket_shading import fit

    x, y, rgb, normal = samples()
    rgb[np.hypot(x, y) < 1.1] = 0
    rgb[y < -1.4] = [151, 94, 63]
    model = fit(x * 0.3, rgb, normal, [150, 93, 63])
    assert model is not None
    colours, normals = model.sample(np.array([[0, 0], [0.3, -0.1]]), 0.7)
    assert np.allclose(colours, [150, 93, 63], atol=2)
    assert np.allclose(np.linalg.norm(normals, axis=1), 1)
    assert np.all(normals[:, 2] < 0)


def test_lid_field_preserves_positions_lash_and_triangles():
    from openfigura.backends.socket_shading import fit, shade_lids

    x, _y, rgb, normal = samples()
    model = fit(x * 0.3, rgb, normal, [150, 93, 63])
    pos = np.zeros((29 * 97, 3))
    pos[:, 1] = 1
    normals = np.tile([0.0, 0.4, -0.916515], (len(pos), 1))
    colors = np.zeros_like(pos)
    tri = [(0, 1, 97)]
    shapes = [(pos, normals, colors, tri)] * 3
    eye = {"half_width": 1, "recess": 0.85}
    out = shade_lids(shapes, eye, True, model)
    for v, n, c, f in out:
        assert v is pos and f is tri
        assert np.allclose(np.linalg.norm(n, axis=1), 1)
        assert np.array_equal(c[: 3 * 97], colors[: 3 * 97])
    assert np.all(out[0][2][400] > 0)
    assert np.all(colors == 0)


def test_no_nearby_triangles_leave_skin_untouched():
    from openfigura.backends.socket_shading import prepare

    eye = {"center": [0, 0, 0], "half_width": 1, "stylized": True}
    normals = np.tile([0.0, 0.0, -1.0], (3, 1))
    before = normals.copy()
    prepare(
        np.full((3, 3), 5.0),
        np.array([[0, 1, 2]]),
        None,
        normals,
        None,
        [eye],
    )
    assert eye["socket_samples"] == 0 and "_field" not in eye
    np.testing.assert_array_equal(before, normals)


def test_narrow_eye_skips_field_without_loading_texture():
    from openfigura.backends.socket_shading import prepare

    eye = {"stylized": False}
    prepare(None, None, None, None, None, [eye])
    assert eye == {"stylized": False}


def test_shallow_transition_limits_normal_change_and_preserves_brow():
    from openfigura.backends.socket_shading import _guard

    initial = np.array([[0, -0.6, -0.8], [0, 0.6, -0.8]])
    target = np.tile([0, 0.8, -0.6], (2, 1))
    skin = _guard(initial, target, 0, lid=False)
    lids = _guard(initial, target, 0, lid=True)
    np.testing.assert_allclose(skin[1], initial[1])
    assert 0 < np.linalg.norm(lids[0] - initial[0]) < 0.11
    assert 0 < np.linalg.norm(skin[0] - initial[0]) < 0.30
    np.testing.assert_allclose(_guard(initial, target, 1, lid=True), target)


def test_brow_pigment_is_limited_to_mobile_skin_and_leaves_lash_intact():
    from openfigura.backends.socket_shading import protect_lid_tone

    skin = [210, 130, 90]
    gray = (np.tile([110, 94, 82], (29 * 97, 1)) / 255) ** 2.2
    before = gray.copy()
    new = protect_lid_tone(gray, skin)
    np.testing.assert_array_equal(before, gray)
    np.testing.assert_array_equal(new[: 3 * 97], gray[: 3 * 97])
    np.testing.assert_array_equal(new[21 * 97 :], gray[21 * 97 :])
    np.testing.assert_array_equal(new[::97], gray[::97])
    assert new[8 * 97 + 48, 0] > gray[8 * 97 + 48, 0]
    for tone in ([170, 90, 50], [175, 150, 125], skin):
        normal = (np.tile(tone, (29 * 97, 1)) / 255) ** 2.2
        np.testing.assert_array_equal(normal, protect_lid_tone(normal, skin))
