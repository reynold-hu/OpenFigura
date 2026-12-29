"""Bound linear-blend stretch by pairwise projection in weight space."""

import numpy as np
from numba import njit


@njit(cache=True)
def _project(v, j, w, poses, edges, lengths, samples, limit, passes):
    # With the two weight rows exchanged, the midpoint corresponds to
    # identical weights, hence a convex combination of rigid rotations.
    # Move both rows only as far as the edge bound requires.
    n = len(v)
    moved = np.zeros(n, np.bool_)
    coords = np.empty((2, 3), np.float64)
    tmp = np.empty((2, 19), np.float64)
    for it in range(passes):
        count = 0
        for row in range(len(edges)):
            k = row if it % 2 == 0 else len(edges) - row - 1
            a, b = edges[k]
            worst = limit
            for s in samples:
                for end in range(2):
                    i = edges[k, end]
                    x, y, z = v[i]
                    for axis in range(3):
                        result = 0.0
                        for c in range(4):
                            weight = w[i, c]
                            if weight > 0:
                                mat = poses[s, j[i, c], axis]
                                result += weight * (
                                    mat[0] * x + mat[1] * y + mat[2] * z + mat[3]
                                )
                        coords[end, axis] = result
                dist = 0.0
                for axis in range(3):
                    dist += (coords[0, axis] - coords[1, axis]) ** 2
                worst = max(worst, np.sqrt(dist) / lengths[k])
            if worst <= limit:
                continue
            count += 1
            moved[a] = moved[b] = True
            fraction = 0.5 * (1 - (limit - 1.08) / (worst - 1.0))
            tmp.fill(0.0)
            for end in range(2):
                i = edges[k, end]
                for c in range(4):
                    tmp[end, j[i, c]] += w[i, c] * (1 - fraction)
                    tmp[1 - end, j[i, c]] += w[i, c] * fraction
            for end in range(2):
                i = edges[k, end]
                total = 0.0
                for c in range(4):
                    index = np.argmax(tmp[end])
                    j[i, c] = index
                    w[i, c] = tmp[end, index]
                    total += tmp[end, index]
                    tmp[end, index] = 0.0
                for c in range(4):
                    w[i, c] /= total
        if not count:
            break
    return moved


def limit_strain(v, tri, j, w, poses):
    i, jj = tri.ravel(), np.roll(tri, 1, axis=1).ravel()
    pairs = np.column_stack((i[i < jj], jj[i < jj])).astype("i4")
    length = np.linalg.norm(v[pairs[:, 0]] - v[pairs[:, 1]], axis=1)
    keep = length > 0.000495
    pairs, length = pairs[keep], length[keep]
    # A small set of maximally distinct poses, followed by all frames.
    pose = poses.reshape(len(poses), -1)
    sample = [0]
    d = np.full(len(pose), np.inf)
    for _ in range(15):
        d = np.minimum(d, np.linalg.norm(pose - pose[sample[-1]], axis=1))
        sample.append(int(d.argmax()))
    moved = np.zeros(len(v), bool)
    for frames in [np.array(sample), np.arange(len(poses))]:
        active = np.arange(len(pairs))
        for _ in range(36):
            touched = _project(
                v, j, w, poses, pairs[active], length[active], frames, 1.66, 1
            )
            if not touched.any():
                break
            moved |= touched
            active = np.flatnonzero(touched[pairs[:, 0]] | touched[pairs[:, 1]])
            if len(active) > 0:
                local = np.unique(pairs[active])
                zone = np.zeros(len(v), bool)
                zone[local] = True
                expanded = np.flatnonzero(zone[pairs[:, 0]] | zone[pairs[:, 1]])
                extra = _project(
                    v,
                    j,
                    w,
                    poses,
                    pairs[expanded],
                    length[expanded],
                    np.array(sample),
                    1.66,
                    14,
                )
                moved |= extra
                touched |= extra
                active = np.flatnonzero(touched[pairs[:, 0]] | touched[pairs[:, 1]])
    # Finish sparse residuals with all poses. Do not overwrite the correction
    # with another pass on the smaller representative set.
    zone = moved.copy()
    for _ in range(16):
        active = np.flatnonzero(zone[pairs[:, 0]] | zone[pairs[:, 1]])
        if not len(active):
            break
        touched = _project(
            v,
            j,
            w,
            poses,
            pairs[active],
            length[active],
            np.arange(len(poses)),
            1.83,
            12,
        )
        moved |= touched
        zone = touched
    return int(moved.sum())
