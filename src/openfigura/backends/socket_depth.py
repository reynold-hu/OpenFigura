"""Ease a recessed socket and its independent lids towards a shared depth.

All local distances are in half widths of the measured eye. Only Z moves.
The geometry gate runs on the actual scan triangles and every lid target.
"""

import cv2 as cv
import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter

from openfigura._vendor import photo_paint as pp
from openfigura.backends.fullbody import ramp
from openfigura.backends.socket_shading import _HALF, _SCALE, _SIZE


@njit(cache=True)
def _project(triangles, rows, lower, upper, delta):
    # As in skin_limits, project the local variables onto violated bounds.
    for _ in range(180):
        worst = 0.0
        for i in range(len(rows)):
            a, b, c = triangles[i]
            x, y, z = rows[i]
            value = x * delta[a] + y * delta[b] + z * delta[c]
            correction = min(upper[i], max(lower[i], value)) - value
            if correction:
                worst = max(worst, abs(correction))
                delta[a] += x * correction
                delta[b] += y * correction
                delta[c] += z * correction
        if worst < 1e-11:
            break


def limit_depth(xyz, faces, requested):
    """Constrain signed area and tilt, treating UV duplicates as one point."""
    if not np.isfinite(requested).all():
        raise ValueError("Nonfinite socket adjustment")
    active = faces[(requested[faces] != 0).any(axis=1)]
    if not len(active):
        return np.zeros_like(requested)
    ids, local = np.unique(active, return_inverse=True)
    nodes, first, inv = np.unique(
        xyz[ids], axis=0, return_index=True, return_inverse=True
    )
    tri = inv.ravel()[local.ravel()].reshape(-1, 3)
    a, b, c = nodes[tri].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    area = np.linalg.norm(normal, axis=1, keepdims=True)
    if np.any(area < 1e-14):
        raise ValueError("Degenerate socket triangles")
    # With XY fixed, the change in the cross product is linear in the
    # three Z displacements. Bound both components and their projection
    # onto the original normal. Zero requests remain pinned.
    x, y, _ = nodes[tri].transpose(2, 0, 1)
    dx = (np.roll(y, 1, 1) - np.roll(y, -1, 1)) / area
    dy = (np.roll(x, -1, 1) - np.roll(x, 1, 1)) / area
    signed = (dx * normal[:, :1] + dy * normal[:, 1:2]) / area
    rows = np.concatenate([signed, dx, dy])
    indices = np.tile(tri, (3, 1))
    delta = requested[ids[first]].astype(float)
    rows[delta[indices] == 0] = 0
    scale = np.maximum(np.linalg.norm(rows, axis=1), 1e-12)
    rows /= scale[:, None]
    lower = np.repeat([-0.5, -1.0, -1.0], len(tri)) / scale
    upper = np.repeat([0.8, 1.0, 1.0], len(tri)) / scale
    _project(indices, rows, lower, upper, delta)
    value = (rows * delta[indices]).sum(1)
    residual = np.max(np.abs(np.clip(value, lower, upper) - value) * scale)
    if residual > 0.05:
        delta *= 0.55 / (0.5 + residual)
    out = np.zeros_like(requested)
    out[ids] = delta[inv.ravel()]
    # Bound the extra edge extension caused by this morph. For a linear
    # transition the maximum edge length occurs at an endpoint.
    i, j = active.ravel(), np.roll(active, 1, axis=1).ravel()
    edge = xyz[i] - xyz[j]
    length = np.linalg.norm(edge, axis=1)
    edge[:, 2] += out[i] - out[j]
    peak = np.max(np.linalg.norm(edge, axis=1) / length)
    if peak > 1.85:
        out *= 0.85 / (peak - 1)
    return out


def _lid_depth(vertices, triangles):
    xy = _HALF + vertices[:, :2] * [_SCALE, -_SCALE]
    z = vertices[:, 2]
    ids, weights = pp.rasterize(xy[triangles], 5 + z[triangles], (_SIZE, _SIZE))
    depth = (z[triangles[ids]] * weights).sum(2)
    depth[ids < 0] = np.nan
    return depth


def _displacement(front, eye):
    valid = np.isfinite(front) & (front > -0.68) & (front < 1.6)
    support = gaussian_filter(valid.astype(float), 33)
    smooth = gaussian_filter(np.where(valid, front, 0.0), 33) / np.maximum(
        support, 1e-6
    )
    y, x = (np.indices(front.shape) - _HALF) / _SCALE
    y = -y
    r = np.hypot(x, y)
    lateral = x * np.sign(eye["center"][0])
    # Narrow the support near the nose, hair and central eye opening.
    # Deep sockets need the lower cheek too.
    recess = eye["recess"]
    mask = (
        ramp((r - 0.42) / 0.54)
        * ramp((2.01 - r) / 0.53)
        * ramp((1.44 - lateral) / 0.51)
        * ramp((1.54 + lateral) / 0.48)
        * (recess + (1 - recess) * ramp((y + 0.06) / 0.64))
        * (1 - recess + recess * ramp((1.62 - abs(y)) / 0.34))
        * ramp((abs(y) - 0.26) / 0.54)
        * ramp((support - 0.25) / 0.30)
    )
    field = np.stack([smooth - 0.09, mask], axis=-1).astype("f")

    def sample(points):
        coords = (_HALF + points[:, :2] * [_SCALE, -_SCALE]).astype("f")
        goal, weight = cv.remap(field, coords[:, None], None, cv.INTER_LINEAR)[:, 0].T
        z = points[:, 2]
        return (
            weight
            * np.clip(goal - z, -0.59, 0.48)
            * ramp((z + 1.17) / 0.51)
            * ramp((2.6 - z) / 0.92)
            * 0.70
        )

    return sample


def _safe(original, changed, triangles):
    """Check actual proposed triangles after projection and rounding."""

    def normals(points):
        a, b, c = points[triangles].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    a, b = normals(original), normals(changed)
    area2 = (a * a).sum(1)
    return bool(
        np.all(area2 > 0)
        and np.all((a * b).sum(1) >= 0.40 * area2)
        and np.all((b * b).sum(1) <= 2.6**2 * area2)
    )


def aperture_weight(y, lids, width):
    """Pin the scan between measured open margins, including a safety band."""
    weight = np.zeros_like(y, dtype=float)
    for sign, shapes in zip((1, -1), lids, strict=True):
        margin = shapes[0][0][:97] / width
        center = margin[np.abs(margin[:, 0]) < 1.15]
        if not len(center):
            return np.zeros_like(weight)
        edge = np.max(sign * center[:, 1])
        weight = np.maximum(weight, ramp((sign * y - edge - 0.035) / 0.19))
    return weight


def ease(vertices, faces, eye, lids, radius, center):
    """Commit a matched face/lid adjustment only if both layers pass."""
    width = eye["half_width"]
    offset = (center - eye["center"]) / width
    radius /= width
    front = eye.pop("_depth")
    for shapes in lids:
        pos, _, _, tri = shapes[-1]
        front = np.fmin(front, _lid_depth(pos / width + offset, np.asarray(tri)))
    sample = _displacement(front, eye)
    xyz = (vertices - eye["center"]) / width
    idx = np.flatnonzero((abs(xyz) < [2.2, 2.2, 3.6]).all(1))
    delta = np.zeros(len(xyz))
    delta[idx] = sample(xyz[idx]) * aperture_weight(xyz[idx, 1], lids, width)
    if not delta.any():
        return False
    delta = limit_depth(xyz, faces, delta)
    moved = delta != 0
    active = faces[moved[faces].any(axis=1)]
    candidate = vertices.copy()
    candidate[moved, 2] += width * delta[moved]
    if not _safe(vertices, candidate, active):
        return False
    pending = []
    for shapes in lids:
        for pos, _, _, tri in shapes:
            points = pos / width + offset
            r = np.linalg.norm(points[:, :2], axis=1)
            # Preserve the mobile margin and the outer pinned rows.
            row = np.arange(len(pos)) // 97
            fade = (
                ramp(row / 4)
                * ramp((22 - row) / 6)
                * ramp((1.67 - abs(points[:, 0])) / 0.27)
            )
            stop = offset[2] - np.sqrt(np.maximum((radius + 0.052) ** 2 - r * r, 0))
            stop += 3 * ramp((r - radius - 0.06) / 0.36)
            requested = np.minimum(
                sample(points) * fade, np.maximum(0, stop - points[:, 2])
            )
            triangles = np.asarray(tri)
            change = limit_depth(points, triangles, requested)
            adjusted = pos.copy()
            adjusted[:, 2] += width * change
            if not _safe(pos, adjusted, triangles):
                return False
            pending.append((pos, adjusted))
    vertices[moved, 2] = candidate[moved, 2]
    for pos, adjusted in pending:
        pos[:, 2] = adjusted[:, 2]
    return True
