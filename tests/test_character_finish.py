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
    from openfigura.backends.character_eyes import _globe, _lid, lid_curves
    from openfigura.backends.character_finish import defects

    for stylized in (False, True):
        mask = np.zeros((30, 40), bool)
        mask[4:8, 2:38] = True
        mask[4:27, 10:30] = True
        contour = lid_curves(mask, 19.5, 14.5, 18.0)
        radius = 1.53 if stylized else 1.64
        h = 1.046 if stylized else 0.345
        globe, _n, _, faces = _globe(
            radius, 0.48, np.full((51, 51, 3), 20, dtype=np.uint8)
        )
        assert not any(defects(np.array(faces)).values())
        assert np.allclose(np.linalg.norm(globe, axis=1), radius)
        for closure in (0, 0.5, 1):
            strips = [
                _lid(
                    radius,
                    1,
                    h,
                    [200, 158, 124],
                    upper,
                    stylized,
                    closure,
                    contour=contour,
                )
                for upper in (True, False)
            ]
            for xyz, _, _, tri in strips:
                assert np.all(np.linalg.norm(xyz, axis=1) >= radius)
                centers = xyz[np.asarray(tri)].mean(axis=1)
                assert np.all(np.linalg.norm(centers, axis=1) >= radius)
            top, bottom = [strip[0][: contour.shape[1]] for strip in strips]
            assert np.all(top[:, 1] >= bottom[:, 1])
            if closure == 1:
                assert np.allclose(top, bottom)
            else:
                assert top[48, 1] > bottom[48, 1]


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
        "closure_samples": 9,
        "max_lid_gap_ratio": 0.009,
        "peak_doubled_edges": 0,
    }
    topology = {"open_edges": 0, "overused_edges": 1, "collapsed_edges": 1}
    assert set(rejection_reasons(audit, topology, finish=True)) == {
        "baseline_intersections",
        "eye_intersections",
        "incomplete_blink",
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


def test_eye_reference_must_match_staged_asset(tmp_path):
    from openfigura.core.ops.fullbody import eye_reference
    from openfigura.core.task import Task

    task = Task.create(tmp_path, "face")
    original = tmp_path / "source.png"
    original.write_bytes(b"artwork")
    assert eye_reference(task, "model") is None
    digest = task.stage_input(original)
    assert eye_reference(task, "model") is None
    task.record(
        "generate", {"input_sha256": digest, "output_sha256": "model", "status": "pass"}
    )
    assert eye_reference(task, "model").read_bytes() == b"artwork"
    assert eye_reference(task, "other") is None
    (task.root / "input" / original.name).write_bytes(b"other artwork")
    with pytest.raises(ValueError, match="changed"):
        eye_reference(task, "model")


def test_iris_pixels_are_transferred_without_invented_glints():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import _globe

    patch = np.full((51, 51, 3), [18, 62, 95], dtype=np.uint8)
    _, _, color, _ = _globe(1.92, 1, patch)
    assert np.allclose(color, (np.array([18, 62, 95]) / 255.0) ** 2.2)
    patch[23:28, 23:28] = [120, 148, 185]
    _, _, changed, _ = _globe(1.92, 1, patch)
    assert np.allclose(changed[-2], (np.array([120, 148, 185]) / 255.0) ** 2.2)
    assert changed.max() <= (185 / 255.0) ** 2.2 + 1e-6


def test_no_reference_keeps_socket_and_original_eye():
    pytest.importorskip("cv2")
    from openfigura.backends import character_eyes as eyes

    assert eyes.locate(None, None, None, None, None, None, source=None) == []


def test_no_eye_audit_does_not_report_a_free_pass_for_moving_eyes():
    from openfigura.core.ops.fullbody import rejection_reasons

    audit = {
        "samples": 121,
        "pairs": 11,
        "collision_frames": 0,
        "baseline_collision_frames": 0,
        "eye_collision_frames": None,
        "peak_doubled_edges": 0,
    }
    topology = {"open_edges": 0, "overused_edges": 0, "collapsed_edges": 0}
    assert rejection_reasons(audit, topology, finish=True, eyes=False) == []
    with pytest.raises(ValueError, match="Incomplete"):
        rejection_reasons(audit, topology, finish=True, eyes=True)


def test_original_portrait_is_chosen_by_output_digest(tmp_path):
    from openfigura.core.ops.fullbody import eye_reference
    from openfigura.core.task import Task, sha256_file

    task = Task.create(tmp_path, "portrait")
    src = task.root / "input" / "portrait.png"
    src.write_bytes(b"portrait")
    task.record(
        "refine_texture",
        {
            "tone": "portrait",
            "portrait_source": "input/portrait.png",
            "portrait_sha256": sha256_file(src),
            "output_sha256": "refined",
            "status": "pass",
        },
    )
    assert eye_reference(task, "refined") == src
    assert eye_reference(task, "different") is None


def test_source_pair_is_not_mirrored(tmp_path):
    cv = pytest.importorskip("cv2")
    from PIL import Image

    from openfigura.backends.character_eyes import source_pair

    rgb = np.full((800, 600, 3), 170, np.uint8)
    for x, c in [(250, (20, 30, 60)), (350, (72, 35, 10))]:
        cv.ellipse(rgb, (x, 140), (12, 14), 0, 0, 360, c, -1)
        cv.line(rgb, (x - 20, 133), (x + 20, 133), c, 3)
    path = tmp_path / "eyes.png"
    Image.fromarray(rgb).save(path)
    right, left = source_pair(path, 0.125, 0.75)
    assert right["source_center"][0] == 350 and left["source_center"][0] == 250
    for item, expected in [(right, [72, 35, 10]), (left, [20, 30, 60])]:
        center = len(item["patch"]) // 2
        assert list(item["patch"][center, center]) == expected
    rgb[:] = 180
    Image.fromarray(rgb).save(path)
    with pytest.raises(ValueError, match="Uncertain"):
        source_pair(path, 0.125, 0.75)


def test_asymmetric_lash_keeps_outer_corner_through_blink():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import lid_curves

    # The iris centre is offset toward the nose. The outer lash extends
    # past the white region and bends upward.
    mask = np.zeros((24, 36), bool)
    mask[6:10, :12] = True
    mask[2:8, 12:31] = True
    mask[6:22, 15:31] = True
    mask[7:12, 31:] = True
    curves = lid_curves(mask, 22.0, 11.0, 14.0)
    upper, lower, shut, thickness = curves
    assert np.all(upper >= lower)
    # The tips move together beyond the aperture. Only the central seam
    # must remain inside the open eye; it should not hook at either end.
    inner = np.abs(np.linspace(-1.9, 1.9, len(upper))) < 0.5
    assert np.all(((lower <= shut) & (shut <= upper))[inner])
    assert np.allclose(upper[[0, -1]], lower[[0, -1]])
    assert np.max(np.abs(np.diff(shut, 2))) < 0.01
    assert np.any(thickness[np.linspace(-1.9, 1.9, len(upper)) > 1.15] > 0)
    assert np.all(thickness[np.linspace(-1.9, 1.9, len(upper)) < -1.15] == 0)
    mirrored = lid_curves(mask[:, ::-1], 13.0, 11.0, 14.0)
    assert np.allclose(curves, mirrored[:, ::-1], atol=1e-6)


def test_static_lash_needs_a_raised_dark_wing():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import raised_lash

    yy, xx = np.indices((240, 240))
    x = (xx - 120) / 40
    y = (120 - yy) / 40
    skin = np.full((240, 240, 3), 180, "u1")
    depth = np.full(x.shape, 1.2)
    wing = (x > 1.1) & (x < 2) & (y > 0.34) & (y < 0.72)
    skin[wing] = 10
    assert not raised_lash(skin, depth, x, y)
    depth[wing] = 0.1
    assert raised_lash(skin, depth, x, y)
    assert not raised_lash(skin, depth, -x, y)
    depth[wing] = -0.9
    assert not raised_lash(skin, depth, x, y)
    skin[wing] = 210
    depth[wing] = 0.1
    assert not raised_lash(skin, depth, x, y)


def test_lower_contrast_eyebrow_bridge_does_not_define_iris(tmp_path):
    cv = pytest.importorskip("cv2")
    from PIL import Image

    from openfigura.backends.character_eyes import source_pair

    rgb = np.full((800, 600, 3), [149, 92, 62], np.uint8)
    for x in [250, 350]:
        cv.line(rgb, (x - 25, 105), (x + 25, 105), (87, 65, 52), 8)
        cv.line(rgb, (x, 105), (x, 140), (87, 65, 52), 5)
        cv.ellipse(rgb, (x, 140), (13, 14), 0, 0, 360, (35, 20, 15), -1)
        cv.line(rgb, (x - 24, 130), (x + 24, 130), (40, 27, 20), 4)
    path = tmp_path / "shadow.png"
    Image.fromarray(rgb).save(path)
    result = source_pair(path, 0.125, 0.75)
    for eye in result:
        assert abs(eye["source_center"][1] - 140) <= 2
        assert eye["source_box"][1] > 120


def test_outer_lid_shading_blends_to_cheek_normal():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import _lid, lid_curves

    mask = np.zeros((30, 40), bool)
    mask[4:8, 2:38] = True
    mask[4:27, 10:30] = True
    contour = lid_curves(mask, 19.5, 14.5, 18.0)
    normal = np.array([0.28, 0, -0.96])
    field = np.broadcast_to(normal, (321, 321, 3)).astype("f")
    for upper in (False, True):
        for t in (0.0, 0.5, 1.0):
            v, n, _, _ = _lid(
                1.53,
                1,
                1,
                [185, 130, 90],
                upper,
                True,
                t,
                pixels=55,
                contour=contour,
                face_normals=field,
            )
            assert np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-5)
            assert np.all((n[np.linalg.norm(v[:, :2], axis=1) > 1.25] @ normal) > 0.99)


def test_cheek_detail_uses_source_and_rejects_occluded_vertices():
    cv = pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import cheek_detail

    # Eye centres in screen coordinates are (100,100) and (200,100).
    refs = [
        {
            "source_center": [200, 100],
            "source_spacing": 100.0,
            "center": [-0.5, 0.8, -0.2],
        },
        {
            "source_center": [100, 100],
            "source_spacing": 100.0,
            "center": [0.5, 0.8, -0.2],
        },
    ]
    source = np.full((300, 300, 3), [210, 145, 100], np.uint8)
    vertices = np.array(
        [[0.75, 0.58, -0.2], [0.75, 0.58, 0.1], [0.75, 0.58, -0.2], [0.50, 0.80, -0.2]]
    )
    normal = np.array([[0, 0, -1], [0, 0, -1], [0, 0, 1], [0, 0, -1]])
    depth = np.full((1024, 1024), -0.2)
    assert np.all(cheek_detail(source, refs, vertices, normal, depth, 500) == 1)
    cv.line(source, (60, 122), (90, 122), (140, 95, 65), 2)
    value = cheek_detail(source, refs, vertices, normal, depth, 500)
    assert 0.4 <= value[0] < 0.85
    assert np.all(value[1:] == 1)


def test_cheek_gain_neutral_elsewhere_and_aligned():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import apply_detail

    doc = {"accessors": [], "bufferViews": []}
    prim = {"attributes": {}}
    data = bytearray(b"base")
    assert apply_detail(doc, data, prim, np.ones(3)) == 0
    assert not prim["attributes"]
    assert apply_detail(doc, data, prim, np.array([1.0, 0.5, 1.0])) == 1
    assert doc["bufferViews"][0]["byteOffset"] == 4
    assert doc["accessors"][0]["normalized"]
    assert data == b"base" + bytes([255] * 4 + [128] * 3 + [255] * 5)
    with pytest.raises(ValueError, match="Existing body"):
        apply_detail(doc, data, prim, np.ones(3))


def test_low_light_socket_pair_and_ambiguity():
    cv = pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import eye_pair

    rgb = np.full((1024, 1024, 3), [120, 65, 45], np.uint8)
    for x in [360, 660]:
        cv.ellipse(rgb, (x, 550), (86, 66), 0, 0, 360, (30, 15, 10), -1)
    pair = eye_pair(rgb)
    assert np.allclose([c for c, w, h in pair], [[360, 550], [660, 550]], atol=1)
    cv.circle(rgb, (810, 550), 55, (30, 15, 10), -1)
    with pytest.raises(ValueError):
        eye_pair(rgb)


@pytest.mark.parametrize("stylized", [True, False])
@pytest.mark.parametrize("side", [-1, 1])
def test_recessed_temple_does_not_cut_through_globe(stylized, side):
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import _lid, lid_curves

    mask = np.zeros((30, 40), bool)
    mask[4:8, 2:38] = True
    mask[4:27, 10:30] = True
    contour = lid_curves(mask, 19.5, 14.5, 18.0)
    for strength in (0.25, 0.5, 0.75, 1.0):
        radius = 1.53 - 0.35 * strength if stylized else 1.64
        slope = side * strength if stylized else 0
        for t in [0, 0.5, 1]:
            margins = []
            for upper in [True, False]:
                v, n, _c, f = _lid(
                    radius,
                    1,
                    0.84 if stylized else 0.33,
                    [120, 70, 49],
                    upper,
                    stylized,
                    t,
                    contour=contour,
                    slope=slope,
                    rim=side * strength,
                )
                assert np.isfinite(n).all()
                assert np.all(np.linalg.norm(v, axis=1) >= radius)
                assert np.all(
                    np.linalg.norm(v[np.asarray(f)].mean(1), axis=1) >= radius
                )
                margins.append(v[:97])
            if t == 1:
                assert np.allclose(*margins)


def test_small_narrow_socket_detection():
    cv = pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import eye_pair

    a = np.full((1024, 1024, 3), 165, np.uint8)
    for x in [345, 655]:
        cv.ellipse(a, (x, 548), (31, 18), 0, 0, 360, (43, 22, 12), -1)
    assert np.allclose([c for c, w, h in eye_pair(a)], [[345, 548], [655, 548]], atol=2)


def test_blink_pins_rim_but_keeps_measured_lash_motion():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import stabilize_lids

    rest = np.zeros((29, 97, 3))
    rest[:, :, 0] = np.linspace(-1.9, 1.9, 97)
    moved = rest.copy()
    moved[:, :, 1] = 0.5
    normal = np.zeros_like(rest)
    normal[:, :, 2] = -1
    colors = np.full_like(rest, 0.5)
    shapes = [
        (v.reshape(-1, 3), normal.reshape(-1, 3), colors.reshape(-1, 3), [])
        for v in [rest, moved]
    ]
    out = stabilize_lids(shapes, {"half_width": 1}, True)
    closed = out[1][0].reshape(rest.shape)
    assert np.array_equal(closed[-1], rest[-1])
    assert np.array_equal(closed[:, [0, -1]], rest[:, [0, -1]])
    assert np.array_equal(closed[0, 48], moved[0, 48])
    assert np.array_equal(out[0][0], rest.reshape(-1, 3))
    assert np.array_equal(moved[:, :, 1], np.full((29, 97), 0.5))


def test_socket_fit_rejects_sparse_and_unilateral_samples():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import fit_skin

    y, x = (np.indices((161, 161)) - 80) / 40.0
    z = 0.2 * x - 0.1 * y + 0.08 * x * x
    rgb = np.full((*x.shape, 3), [124, 72, 53], dtype=np.uint8)
    z[x < 0] = np.nan
    assert fit_skin(x, y, z, rgb, [124, 72, 53], 0.8) is None
    z[:] = 0.2 * x - 0.1 * y + 0.08 * x * x
    z[::5, ::4] = 1.8
    coeff = fit_skin(x, y, z, rgb, [124, 72, 53], 0.8)
    assert np.allclose(coeff[:, 0], [0, 0.2, -0.1, 0.08, 0, 0], atol=0.005)
    assert np.allclose(coeff[0, 1:], [124, 72, 53], atol=0.01)


def test_fitted_skin_is_shared_by_both_lids_and_not_serialized():
    import json

    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import attach, lid_curves

    doc = {
        "meshes": [],
        "nodes": [{}],
        "buffers": [{}],
        "bufferViews": [],
        "accessors": [],
        "materials": [],
        "animations": [{"samplers": [], "channels": []}],
        "skins": [{"joints": [0] * 5}],
    }
    mask = np.zeros((30, 40), bool)
    mask[4:8, 2:38] = True
    mask[4:27, 10:30] = True
    skin = [120, 70, 50]
    fit = np.zeros((6, 4))
    fit[0, 1:] = skin
    eyes = [
        {
            "center": [x, 0.8, -0.1],
            "half_width": 0.02,
            "half_height": 0.016,
            "source_box": [0, 0, 36, 24],
            "source_half_width": 18,
            "stylized": True,
            "patch": np.full((73, 73, 3), 40, np.uint8),
            "skin": skin,
            "skin_fit": fit,
            "contour": lid_curves(mask, 19.5, 14.5, 18),
            "pixels": 55,
            "surround": np.full((321, 321, 3), skin, np.uint8),
            "lash": np.array([35, 28, 20]),
            "face_normals": None,
            "recess": 1.0,
        }
        for x in (-0.04, 0.04)
    ]
    buf = bytearray()
    attach(doc, buf, eyes, np.zeros(3), 1.0, np.zeros(3))
    assert len(doc["meshes"]) == 6
    assert doc["buffers"][0]["byteLength"] == len(buf)
    assert all("surround" not in eye and "skin_fit" not in eye for eye in eyes)
    json.dumps(eyes, allow_nan=False)
    for mesh in doc["meshes"]:
        if "Lid." in mesh["name"]:
            prim = mesh["primitives"][0]
            assert len(prim["targets"]) == 2
            assert doc["accessors"][prim["attributes"]["COLOR_0"]]["count"] == 29 * 97


def test_blink_closes_even_when_a_long_lash_reaches_the_pinned_strip():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import _lid, stabilize_lids

    contour = np.zeros((4, 97))
    contour[0, 6:52] = 0.5
    contour[1, 6:52] = -0.5
    margins = []
    for upper in [True, False]:
        shapes = [
            _lid(1.53, 1, 0.9, [120, 70, 50], upper, True, t, contour=contour)
            for t in (0, 0.5, 1)
        ]
        out = stabilize_lids(shapes, {"half_width": 1}, upper, contour)
        assert np.array_equal(out[0][0][-97:], out[2][0][-97:])
        margins.append(out[2][0][:97])
    np.testing.assert_allclose(*margins, atol=1e-8)


def test_blink_audit_rejects_missing_and_nonfinite_evidence():
    from openfigura.core.ops.fullbody import rejection_reasons

    audit = {
        "samples": 121,
        "pairs": 11,
        "collision_frames": 0,
        "baseline_collision_frames": 0,
        "eye_collision_frames": 0,
        "peak_doubled_edges": 0,
    }
    topology = {"open_edges": 0, "overused_edges": 0, "collapsed_edges": 0}
    for samples, gap in [(8, 0), (9, float("nan")), (9, -1), (9, None)]:
        audit.update(closure_samples=samples, max_lid_gap_ratio=gap)
        with pytest.raises(ValueError, match="Incomplete"):
            rejection_reasons(audit, topology, finish=True)
    audit.update(closure_samples=9, max_lid_gap_ratio=1e-7)
    assert not rejection_reasons(audit, topology, finish=True)


def test_outer_crease_transfer_leaves_lash_and_iris_alone():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import stabilize_lids

    rest = np.zeros((29, 97, 3))
    rest[:, :, 0] = np.linspace(-1.9, 1.9, 97)
    rest[:, :, 1] = np.linspace(0, -1.9, 29)[:, None]
    xyz = rest.reshape(-1, 3)
    shapes = [(xyz, xyz, np.ones_like(xyz), [])]
    eye = {
        "center": [0.1, 0.8, 0.0],
        "half_width": 1,
        "half_height": 0.36,
        "source_center": [50, 50],
        "source_half_width": 20,
        "crease_map": np.full((101, 101), 0.3, "f"),
    }
    colors = stabilize_lids(shapes, eye, False)[0][2].reshape(rest.shape)
    assert np.all(colors[:3] == 1)
    assert np.all(colors[4, 48] == 1)
    assert np.all(colors[5, 85] < 1)
    assert np.all(colors[5, 11] == 1)
    assert np.all(colors[15, 48] < 1)


def test_forehead_detail_is_source_bound_and_excludes_grey_hair():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import cheek_detail

    eyes = [
        {
            "center": [-0.5, 0.3, 0.0],
            "source_center": [150, 100],
            "source_spacing": 100,
        },
        {"center": [0.5, 0.3, 0.0], "source_center": [50, 100], "source_spacing": 100},
    ]
    rgb = np.full((200, 200, 3), [230, 195, 175], "u1")
    vertex = np.array([[0.0, 0.9, 0.0]])
    normal = np.array([[0.0, 0.0, -1]])
    depth = np.zeros((1024, 1024))

    def sample():
        return cheek_detail(rgb, eyes, vertex, normal, depth, 4)[0]

    assert sample() == 1
    rgb[39:42, 80:120] = [200, 165, 145]
    assert 0.5 < sample() < 1
    rgb[39:42, 80:120] = [160, 160, 160]
    assert sample() == 1


def test_detect_iris_cores_under_wide_connected_lashes():
    cv = pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import eye_pair

    rgb = np.full((1024, 1024, 3), 190, np.uint8)
    for x in [340, 670]:
        cv.ellipse(rgb, (x, 610), (36, 44), 0, 0, 360, (12, 12, 12), -1)
        cv.rectangle(rgb, (x - 95, 560), (x + 95, 594), (12, 12, 12), -1)
    detection = {}
    pair = eye_pair(rgb, detection=detection)
    assert detection == {"joined_lash": True}
    assert np.allclose([c[0] for c, w, h in pair], [340, 670], atol=2)
    # Another plausible core makes the fallback unsafe.
    cv.circle(rgb, (807, 600), 35, (12, 12, 12), -1)
    with pytest.raises(ValueError):
        eye_pair(rgb)


def test_static_lash_mask_excludes_brow_and_opposite_side():
    pytest.importorskip("cv2")
    from openfigura.backends.socket_shading import _lash_texels

    points = np.array(
        [
            [1.6, 0.45, 0],
            [-1.6, 0.45, 0],
            [0, 1.35, 0],
            [0, -0.98, 0.2],
            [0, 0, 3],
            [1.5, 0, 0],
        ]
    )
    rgb = np.zeros((6, 3))
    skin = [189, 133, 110]
    rgb[-1] = skin
    assert _lash_texels(points, rgb, skin, 1, 0.85).tolist() == [
        True,
        False,
        False,
        True,
        False,
        False,
    ]


def test_lash_repair_protects_shared_uv_and_source_bytes():
    pytest.importorskip("cv2")
    from openfigura.backends.socket_shading import clean_lashes

    eye = {
        "center": [1, 0, 0],
        "half_width": 1.0,
        "half_height": 1.0,
        "skin": [210, 150, 130],
        "raised_lash": True,
    }
    xyz = np.array(
        [[1.0, 0, 0], [2.0, 0, 0], [1.0, 1, 0], [5, 0, 0], [6, 0, 0], [5, 1, 0]]
    )
    uv = np.array([[0.1, 0.1], [0.4, 0.1], [0.1, 0.4]] * 2)
    tri = np.arange(6).reshape(-1, 3)
    tex = np.zeros((40, 40, 3), np.uint8)
    assert clean_lashes(tex, xyz, tri, uv, [eye]) is None
    eye["joined_lash"] = True
    assert clean_lashes(tex, xyz, tri, uv, [eye]) is None
    uv[3:] += 0.4
    changed = clean_lashes(tex, xyz, tri, uv, [eye])
    assert changed[6, 6].tolist() == eye["skin"]
    assert not changed[22, 22].any()
    assert not tex.any()


def test_source_extent_preserves_full_contour_and_rejects_truly_wide_eyes():
    pytest.importorskip("cv2")
    from openfigura.backends.character_eyes import _source_extent

    mask = np.ones((20, 40), bool)
    assert _source_extent(mask, 4, 60) / 60 >= 0.29
    mask[1:, :2] = mask[1:, -2:] = False
    original = mask.copy()
    assert _source_extent(mask, 4, 60) == 16
    np.testing.assert_array_equal(mask, original)
    assert _source_extent(mask, 4, 80) == 18


def test_source_pair_needs_independent_row_evidence_for_double_pairs(tmp_path):
    cv = pytest.importorskip("cv2")
    from PIL import Image

    from openfigura.backends.character_eyes import source_pair

    rgb = np.full((800, 600, 3), 170, np.uint8)
    for x in (250, 350):
        for y in (115, 148):
            cv.ellipse(rgb, (x, y), (12, 10), 0, 0, 360, (20, 30, 60), -1)
            cv.line(rgb, (x - 20, y - 4), (x + 20, y - 4), (20, 30, 60), 3)
    path = tmp_path / "brows.png"
    Image.fromarray(rgb).save(path)
    for rows in (None, (0.165, 0.165), (0.144, 0.185)):
        with pytest.raises(ValueError, match="Uncertain"):
            source_pair(path, 0.125, 0.75, expected_rows=rows)
    items = source_pair(path, 0.125, 0.75, expected_rows=(0.185, 0.185))
    assert [item["source_center"] for item in items] == [[350, 148], [250, 148]]


def test_support_plane_requires_low_web_and_both_feet():
    from openfigura.backends.character_finish import support_plane

    z = np.linspace(-0.09, 0.08, 20)
    feet = np.column_stack((np.full_like(z, 0.06), np.full_like(z, 0.008), z))
    p = np.vstack(([0, 0.004, 0], feet, feet * [-1, 1, 1]))
    gap = p[:, 0] == 0
    cut = support_plane(p, gap, 0.05)
    assert 0.004 < cut < 0.008
    assert support_plane(p, gap & False, 0.05) is None
    assert support_plane(p[:21], gap[:21], 0.05) is None
    p[0, 1] = 0.018
    assert support_plane(p, gap, 0.05) is None
