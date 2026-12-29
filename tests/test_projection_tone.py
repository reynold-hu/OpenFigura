import pytest


def test_projection_reduces_light_step_without_blurring_detail():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends.projection_tone import balance_patch

    base = np.full((128, 128, 3), [190, 135, 125], dtype=float)
    ref = base + [45, 50, 45]
    ref[60:62, 50:80] -= 45
    mask = np.zeros((128, 128), dtype="uint8")
    mask[14:114, 14:114] = 255
    out, alpha, stats = balance_patch(ref, base, mask)
    assert np.all(alpha[mask == 0] == 0)
    assert 0 <= alpha[14, 64] < 0.02 and alpha[60, 64] == 1
    assert np.max(np.diff(alpha[:, 64])) < 0.12
    assert stats["samples"] > 100
    assert (out[45, 64] - base[45, 64]).max() < 16
    assert (out[59, 64] - out[60, 64]).min() > 40
    assert np.isfinite(out).all()


def test_patch_does_not_fill_invalid_or_tiny_masks():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends.projection_tone import balance_patch

    base = np.zeros((64, 64, 3))
    mask = np.zeros((64, 64), dtype="uint8")
    mask[20:23, 20:23] = 255
    with pytest.raises(ValueError):
        balance_patch(base, base, mask)


def test_bright_neutral_accent_and_dark_detail_do_not_get_tinted():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from openfigura.backends.projection_tone import balance_patch

    base = np.full((100, 100, 3), [190, 135, 125], dtype=float)
    ref = base + [45, 50, 45]
    mask = np.full((100, 100), 255, dtype="uint8")
    base[40:55, 5:12] = 20
    ref[40:55, 5:12] = 225
    ref[41, 50] = [28, 22, 20]
    out, alpha, _ = balance_patch(ref, base, mask)
    assert alpha[45, 7] > 0.98
    assert np.allclose(out[45, 7], 225)
    assert (out[41, 50] > 12).all()
