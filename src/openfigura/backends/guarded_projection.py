"""Conservative source transfer for a calibrated 8-bit sRGB atlas."""


def guard_projection(texture, projected):
    """Attenuate likely colour spills, returning the effective transfer fraction.

    The projection already includes view confidence. Protect midtone contours
    with a low baseline, accept details on light surfaces and allow neutral
    highlights on very dark ones. A warm, bright jump onto a dark surface
    often indicates that adjacent skin landed on hair or eyelashes. These
    are colour heuristics, not inferred material or anatomy labels.
    """
    import numpy as np

    def ramp(x):
        y = np.clip(x, 0, 1)
        return y * y * (3 - 2 * y)

    out = texture.copy()
    gain = np.empty(texture.shape[:2], dtype=np.float32)
    # Bound the working set on large atlases.
    for start in range(0, len(texture), 128):
        rows = slice(start, start + 128)
        base = texture[rows, :, :3].astype(np.float32)
        ref = projected[rows, :, :3].astype(np.float32)
        delta = ref - base
        grey = base.mean(-1)
        light = ramp((grey - 105) / 70)
        black = 1 - ramp((grey - 19) / 16)
        chroma = np.ptp(ref, axis=-1)
        safe = 1 - ramp((delta.mean(-1) - 37) / 55) * ramp((chroma - 15) / 28)
        amount = 0.02 + 0.9 * np.maximum(light, black * safe)
        limit = 52 + light * 80 + black * (1 - ramp((chroma - 18) / 20)) * 80
        amount *= np.minimum(1, limit / np.maximum(np.abs(delta).max(-1), 1))
        out[rows, :, :3] = np.rint(base + amount[..., None] * delta).astype("uint8")
        gain[rows] = amount
    return out, gain
