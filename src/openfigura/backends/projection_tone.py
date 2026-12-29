"""Match a masked photo to the local rendered atlas in camera space.

This adapter uses the existing image-to-3dlab rasterizer. Atlas-space
smoothing would mix unrelated UV islands. No inferred pixels are painted
outside the permitted source mask.
"""

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from openfigura._vendor import photo_paint as pp


def balance_patch(reference, base, mask):
    """Remove broad exposure differences, preserving high-frequency source features."""
    coverage = mask.astype(float) / 255
    active = coverage > 0
    distance = distance_transform_edt(np.pad(active, 1))[1:-1, 1:-1]
    radius = float(distance.max())
    if radius < 5 or active.sum() < 100:
        raise ValueError("Insufficient projected area for tone matching")
    width = max(4.0, 0.48 * radius)
    alpha = coverage * pp.smoothstep(distance - 0.5, 0.0, width)
    delta = reference.astype(float) - base
    valid = active & (coverage > 0.5)
    if valid.sum() < 64:
        raise ValueError("Insufficient opaque samples for tone matching")
    center = np.median(delta[valid], axis=0)
    # Reject mismatched dark eyes and hair when estimating the illumination
    # field. Evaluate the correction on the unfiltered reference.
    error = np.linalg.norm(delta - center, axis=-1)
    weights = alpha / (1 + (error / 48.0) ** 4)
    sigma = max(2.0, radius * 0.23)
    support = gaussian_filter(weights, sigma)
    field = gaussian_filter(delta * weights[..., None], (sigma, sigma, 0))
    field /= np.maximum(support[..., None], 1e-8)
    # Keep dark source detail out of the black clipping range. If a
    # near-neutral highlight lands on a very dark accessory retain the
    # original projection there instead of mixing in the unrelated base.
    low = reference.min(axis=2).astype(float)
    neutral = 1 - pp.smoothstep(np.ptp(reference.astype(float), axis=2), 20, 48)
    accent = neutral * pp.smoothstep(low, 135, 180) * (1 - pp.smoothstep(base.max(axis=2), 45, 105))
    alpha = np.maximum(alpha, coverage * accent)
    amount = pp.smoothstep(low, 22, 115) * (1 - accent)
    adjusted = reference.astype(float) - np.clip(field, -64.0, 64.0) * 0.79 * amount[..., None]
    return (
        np.clip(adjusted, 0, 255),
        alpha,
        dict(
            samples=int(valid.sum()),
            feather_px=round(width, 2),
            sigma_px=round(sigma, 2),
            median_delta_rgb=center.tolist(),
        ),
    )


def balance_view(view, positions, uvs, faces, texture, scale):
    """Use the closest visible triangle to sample the existing base colour."""
    x, y, z = pp.project(pp.to_view_space(positions, mesh_scale=scale), view)
    pixels = view.image.copy()
    hit, bary = pp.rasterize(np.stack((x, y), axis=1)[faces], z[faces], pixels.shape[:2])
    keep = (hit >= 0) & (pixels[:, :, 3] > 0)
    rows, cols = np.where(keep)
    if not len(rows):
        raise ValueError("Empty projected mask")
    box = np.s_[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]
    coords = (uvs[faces[hit[keep]]] * bary[keep, :, None]).sum(axis=1)
    base = np.zeros((*keep[box].shape, 3), float)
    base[keep[box]] = pp.sample_rgb(
        texture, coords[:, 0] * texture.shape[1], coords[:, 1] * texture.shape[0]
    )
    pixels[~keep, 3] = 0
    patch = pixels[box]
    adjusted, alpha, stats = balance_patch(patch[..., :3], base, patch[..., 3])
    patch[..., :3] = np.rint(adjusted).astype("uint8")
    patch[..., 3] = np.rint(alpha * 255).astype("uint8")
    return pp.View(pixels, view.cam_to_world, view.fov_x, view.name), stats
