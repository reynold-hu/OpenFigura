"""Bound edge strain using the actual welded rim, keeping both lash lines fixed."""

import numpy as np


def relax(pts, faces, m, rim, cap=1.8):
    n = pts.shape[1]
    rest = np.vstack([pts[0], rim])
    links = np.unique(
        np.sort(
            np.stack((faces, np.roll(faces, 1, axis=1)), axis=-1).reshape(-1, 2), axis=1
        ),
        axis=0,
    )
    free = (np.arange(len(rest)) >= 2 * m) & (np.arange(len(rest)) < n)
    links = links[free[links].any(1)]
    a, b = links.T
    bound = cap * np.linalg.norm(rest[a] - rest[b], axis=1)
    pf = np.vstack([pts[2], rim])
    for _ in range(880):
        delta = pf[a] - pf[b]
        factor = 1 - bound / np.maximum(np.linalg.norm(delta, axis=1), 1e-8)
        if factor.max(initial=0) < 0.003:
            break
        diff = delta * factor.clip(0)[:, None]
        shift = np.array(
            [
                np.bincount(b, weights=row, minlength=len(rest))
                - np.bincount(a, weights=row, minlength=len(rest))
                for row in diff.T
            ]
        ).T
        pf[free] += shift[free] * 0.28
    pts[1] += (pf[:n] - pts[2]) * 0.5
    pts[2] = pf[:n]
    return pts
