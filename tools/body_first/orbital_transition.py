"""Depth and source detail transfer for connected eye patches in Blender coordinates."""

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d, label, map_coordinates
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve


def blend(a, points, v, protected):
    """Fair the welded rim and its supporting sheets without moving the globes."""
    import robust_laplacian as rl

    h = a["points"].copy()
    rings = a["rings"]
    n = rings[0]
    m = int(a["m"])
    t = a["faces"]
    r = float(a["radius"])
    h[:, :n] = points
    p = h[2].copy()
    tall = np.ptp(h[0, : 2 * m, 2]) > np.ptp(h[0, : 2 * m, 0])
    chart = p.copy()
    chart[:, 1] *= 0.45
    L, M = rl.mesh_laplacian(chart, t)
    mass = M.diagonal().clip(1e-5)
    E = L.T @ diags(1 / mass) @ L
    A = E * 0.060 + diags(mass)
    free = np.arange(2 * m, rings[-2])
    z = p[:, 1]
    delta = np.zeros(len(z))
    delta[free] = spsolve(A.tocsr()[free, :][:, free], -(E @ z)[free] * 0.060)
    band = np.interp(
        np.arange(len(z)),
        [0, n * 0.3, n, rings[2], rings[4], rings[-2]],
        [0, 0.35, 1, 1, 0.28, 0],
    )
    sign = np.sign(a["center"][0])
    x = p[:, 0] * sign
    weight = np.clip((p[:, 1] - 0.74) / 0.74, 0, 1) * np.clip(
        (1.85 - np.abs(x)) / 0.55, 0, 1
    )
    delta = np.clip(delta, -0.22, 0.22) * band * weight * (0.60 if tall else 1.22)
    # eye clearance for all poses
    limit = np.sqrt(np.maximum((r + 0.045) ** 2 - h[:, :, 0] ** 2 - h[:, :, 2] ** 2, 0))
    req = np.minimum(0, (limit - h[:, :, 1]).max(0))
    delta = np.maximum(delta, req)
    # Use a smooth field shared with the nearby hidden sheets.
    from scipy.spatial import cKDTree

    c = a["center"]
    width = float(a["width"])

    ids = np.flatnonzero(np.linalg.norm(v - c, axis=1) < r * width * 2.07)
    ids = np.setdiff1d(ids, protected)
    more = (v[ids] - c) / width
    tree = cKDTree(p)

    def sample(q):
        dist, idx = tree.query(q, k=24)
        weight = np.exp(-(dist**2) / 0.063)
        return (weight * delta[idx]).sum(1) / (weight.sum(1) + 0.12)

    change = sample(more)
    change = np.maximum(
        change,
        np.minimum(
            0,
            np.sqrt(np.maximum((r + 0.045) ** 2 - more[:, 0] ** 2 - more[:, 2] ** 2, 0))
            - more[:, 1],
        ),
    )
    keep = (abs(change) > 0.00001) & (more[:, 1] > 0.55)
    ids = ids[keep]
    more = more[keep]
    more[:, 1] += change[keep]
    for pose in h:
        pose[:n, 1] += sample(pose[:n])
    h = np.concatenate([h[:, :n], np.tile(more[None], (3, 1, 1))], axis=1)

    # slim contact ridge on both sides of the lid
    profile = (np.sin(np.arange(2 * m) * np.pi / m) ** 2) ** 0.6
    row = np.arange(n) // (2 * m)
    bump = np.tile(profile, n // (2 * m)) * np.exp(-(((row - 1.6) / 1.65) ** 2))
    h[:, :n, 1] += (
        bump * (0.024 if tall else 0.043) * np.array([0.85, 0.93, 1])[:, None]
    )
    import orbital_strain as strain

    lookup = np.full(len(v), -1)
    lookup[ids] = np.arange(len(ids))
    border = a["ids"][n : rings[1]]
    rim = (v[border] - c) / width
    slot = lookup[border]
    rim[slot >= 0] = more[slot[slot >= 0]]
    if not tall:
        strain.relax(h[:, :n], t[t.min(1) < n], m, rim, 1.7)
    if tall:
        d0 = h[:, :n, 1] - points[:, :, 1]
        d0 = d0.reshape(3, -1, 2 * m)
        d0 = gaussian_filter1d(d0, 2.6, axis=2, mode="wrap")
        h[:, :n, 1] = points[:, :, 1] + d0.reshape(3, n)
    # Freeze corners of the free lid margin and first rows.
    arc = np.abs(np.sin(np.arange(2 * m) * np.pi / m))
    falloff = np.tile(np.clip((arc - 0.19) / 0.38, 0, 1), n // (2 * m))
    falloff = np.maximum(falloff, np.clip((row - 2) / 6, 0, 1))
    h[:, :n, 1] = points[:, :, 1] + (h[:, :n, 1] - points[:, :, 1]) * falloff
    if tall:
        for pose in h[1:]:
            # Interpolate the lower cheek in local screen coordinates up to the actual rim.
            xy = pose[:, [0, 2]]
            take = np.r_[np.arange(0, n, 4), n + slot[slot >= 0]]
            fun = RBFInterpolator(xy[take], pose[take, 1], smoothing=0.55)
            z = fun(xy[:n])
            fade = np.clip((row - 2) / 5, 0, 1) * np.clip(
                (n // (2 * m) - row) / 2, 0, 1
            )
            pose[:n, 1] += fade * (z - pose[:n, 1]) * 0.68
    h[2, m + 1 : 2 * m] = h[2, m - 1 : 0 : -1]
    if not np.isfinite(h).all():
        raise ValueError("Nonfinite face refinement")
    return h, np.r_[a["ids"][:n], ids]


def detail(rgb, e, p):
    w = e["source_half_width"]
    cx, cy = e["source_center"]
    gray = rgb.astype("f") @ np.array([0.299, 0.587, 0.114], "f")
    x, z = p[:, 0], p[:, 2]
    coords = np.array([cy - w * z, cx - w * x])

    def sample(a):
        return map_coordinates(a, coords, order=1, mode="nearest")

    fine = gaussian_filter(gray, 0.65)
    ink = sample(fine) - sample(gaussian_filter(fine, max(w * 0.104, 1.2)))
    light = sample(fine)
    support = np.clip((light - 94) / 40, 0, 1)
    ratio = e["source_half_height"] / w
    lateral = np.clip((np.sign(e["center"][0]) * x - 1.05) / 0.25, 0, 1)
    lower = np.clip((-z - ratio * 1.18) / 0.23, 0, 1)
    # Only skin outside lashes and below brow
    support *= np.maximum(lower, lateral) * np.clip((0.52 - z) / 0.28, 0, 1)
    return (support * np.clip(ink / 40, -0.45, 0.23)).astype("f")


def lash(rgb, e, p, m, n):
    w = e["source_half_width"]
    cx, cy = e["source_center"]
    l, t, b, h = e["source_box"]
    crop = rgb[t : t + h, l : l + b].mean(2)
    components, _ = label(crop < 85, structure=np.ones((3, 3)))
    limits = np.bincount(components.ravel())
    if len(limits) < 2:
        raise ValueError("Missing reference")
    mask = components == (limits[1:].argmax() + 1)
    x, z = p[:n, 0], p[:n, 2]
    from_center = x * np.sign(e["center"][0])

    q = np.pad(mask.astype("f"), 2)
    coords = np.array([cy - t - w * z + 2, cx - l - w * x + 2])
    v = map_coordinates(gaussian_filter(q, 0.8), coords, order=1, mode="constant")
    j = np.arange(n) % (2 * m)
    rows = np.arange(n) // (2 * m)
    region = (j <= m) & (z > 0) & (rows > 0)
    # restrict to the upper edge of the segmented ink, not the full pupil
    boundary = np.argmax(mask, axis=0)
    col = np.clip(np.rint(coords[1] - 2).astype(int), 0, b - 1)
    depth = coords[0] - 2 - boundary[col]
    v *= (
        region
        * np.clip((0.38 * w - depth) / (0.13 * w), 0, 1)
        * np.clip((from_center + 0.68) / 0.56, 0, 1)
    )
    return v * np.clip((from_center - 0.12) / 0.72, 0, 1)


def reference_layers(image, eye, a, points):
    """Use open-pose positions as material coordinates for all three keys."""
    p = a["points"][0].copy()
    m = int(a["m"])
    n = int(a["rings"][0])
    if points.shape != (3, n, 3) or n % (2 * m):
        raise ValueError("Invalid lid rows")
    p[:n] = points[0]
    x, y, w, h = eye["source_box"]
    if (
        min(x, y) < 0
        or min(w, h) < 1
        or x + w > image.shape[1]
        or y + h > image.shape[0]
    ):
        raise ValueError("Source eye outside reference")
    tall = np.ptp(p[: 2 * m, 2]) > np.ptp(p[: 2 * m, 0])
    if not 0 < eye["source_half_width"] < eye["source_spacing"]:
        raise ValueError("Invalid source eye width")
    return (
        np.zeros(len(p)) if tall else detail(image, eye, p),
        lash(image, eye, p, m, n) if tall else np.zeros(n),
    )
