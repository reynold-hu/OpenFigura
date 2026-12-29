import pytest

np = pytest.importorskip("numpy")
cv = pytest.importorskip("cv2")
from openfigura.backends.portrait_projection import register, eye_contour


def test_register_same_source_and_reject_other_capture():
    rng = np.random.default_rng(42)
    ref = cv.GaussianBlur(rng.integers(0, 256, (256, 256, 3), dtype=np.uint8), (9, 9), 2)
    small = cv.resize(ref, (128, 128))
    mask = np.zeros((128, 128), dtype=np.uint8)
    mask[12:-12, 12:-12] = 255
    points = rng.uniform(30, 100, (478, 2))
    warp, score = register(ref, small, mask, points * 2, points)
    assert score > .98
    assert np.allclose(warp[:, :2], np.eye(2)*2, atol=.03)
    with pytest.raises(ValueError):
        register(ref, np.flip(small, axis=1), mask, points*2, points)
    with pytest.raises(ValueError):
        register(small, small, mask, points, points)


def test_eye_needs_visible_local_feature():
    img = np.full((100, 100, 3), 180, dtype=np.uint8)
    with pytest.raises(ValueError):
        eye_contour(img, (50, 50), 20)
    img[48:54, 40:61] = 30
    center, size = eye_contour(img, (50, 50), 20)
    assert np.allclose(center, [50, 50.5])
    assert list(size) == [21, 6]
    with pytest.raises(ValueError):
        eye_contour(img, (0, 3), 20)
