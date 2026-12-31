"""Share visible skin colour and normals across separate stylized eyelids.

The local frame is centred on the measured eye. One unit is half its
width, with +Y up and -Z facing the camera. Never edit geometry here.
"""

from dataclasses import dataclass

import cv2 as cv
import numpy as np
from scipy.interpolate import RBFInterpolator

from openfigura._vendor import photo_paint as pp
from openfigura.backends.fullbody import ramp

_HALF = 160
_SCALE = 80
_SIZE = 2 * _HALF + 1


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def _mix(a, b, weight):
    return a + (b - a) * np.asarray(weight)[..., None]


@dataclass
class SkinField:
    spline: RBFInterpolator
    plane: np.ndarray
    rgb: np.ndarray
    count: int

    def sample(self, xy, recess):
        values = self.spline(xy)
        # Keep a smooth trend through the unobserved opening. Normals from
        # a concave painted iris can otherwise flip the upper lid inwards.
        trend = self.plane[0] + xy @ self.plane[1:]
        trend[:, 2] = np.minimum(trend[:, 2], -0.44)
        trend[:, 1] = (
            np.clip(self.plane[0, 1], -0.28, 0.16)
            + np.clip(self.plane[2, 1], 0.09, 0.38) * xy[:, 1]
        )
        local = values[:, 3:]
        local[:, 2] = np.minimum(local[:, 2], -0.28)
        normal = _unit(_mix(_unit(trend), _unit(local), 0.52 * recess))
        return np.clip(values[:, :3], 0, 255), normal


def fit(depth, rgb, normal, skin):
    """Sample on a fixed lattice to bound the dense thin-plate solve."""
    i, j = np.mgrid[4:_SIZE:12, 4:_SIZE:12]
    x, y = (j - _HALF) / _SCALE, (_HALF - i) / _SCALE
    z, c, n = depth[i, j], rgb[i, j].astype(float), normal[i, j]
    r = np.hypot(x, y)
    valid = (
        (r > 1.17)
        & (r < 2.05)
        & (np.linalg.norm(c - skin, axis=2) < 68)
        & np.isfinite(n).all(axis=2)
        & (n[:, :, 2] < -0.28)
        & (z > -0.95)
        & (z < 2)
    )
    xy = np.column_stack((x[valid], y[valid]))
    if len(xy) < 48 or np.any(xy.min(0) > -0.6) or np.any(xy.max(0) < 0.6):
        return None
    design = np.column_stack((np.ones(len(xy)), xy))
    plane, _, rank, _ = np.linalg.lstsq(design, n[valid], rcond=None)
    if rank != 3:
        return None
    spline = RBFInterpolator(xy, np.column_stack((c[valid], n[valid])), smoothing=0.24)
    return SkinField(spline, plane, np.nan_to_num(rgb.astype("f")), len(xy))


def _guard(original, fitted, recess, *, lid):
    """Limit tilt on shallow scans where a grazing key light exposes the seam."""
    delta = fitted - original
    length = np.linalg.norm(delta, axis=1)
    limit = 0.09 if lid else 0.25
    weight = np.minimum(limit / np.maximum(length, 1e-8), 1)
    if not lid:
        # Protect the brow and the steep silhouette at the temples.
        weight *= ramp((-original[:, 2] - 0.52) / 0.35)
        weight *= ramp((-original[:, 1] - 0.08) / 0.25)
    return _unit(_mix(original, fitted, recess + (1 - recess) * weight))


def prepare(vertices, faces, uv, normals, texture, eyes):
    """Sample the actual post-surgery surface once, before writing normals."""
    for eye in eyes:
        if not eye["stylized"]:
            continue
        xyz = (vertices - eye["center"]) / eye["half_width"]
        near = (abs(xyz) < [2.4, 2.4, 4]).all(axis=1)
        tri = faces[near[faces].all(axis=1)]
        eye["socket_samples"] = 0
        if not len(tri):
            continue
        screen = _HALF + xyz[:, :2] * [_SCALE, -_SCALE]
        ids, weights = pp.rasterize(screen[tri], 5 + xyz[tri, 2], (_SIZE, _SIZE))
        corners = tri[ids]

        def sample(attr, corners=corners, weights=weights):
            return (attr[corners] * weights[..., None]).sum(axis=2)

        coords = sample(uv) * texture.shape[1::-1]
        rgb = pp.sample_rgb(texture, *coords.reshape(-1, 2).T).reshape(_SIZE, _SIZE, 3)
        depth = sample(xyz[:, 2:])[:, :, 0]
        depth[ids < 0] = np.nan
        rgb[ids < 0] = 0
        field = fit(depth, rgb, sample(normals), eye["skin"])
        if field is None:
            continue
        eye["socket_samples"] = field.count
        eye["_field"] = field
        eye["_depth"] = depth
        idx = np.flatnonzero(near)
        x, y, z = xyz[idx].T
        recess = eye["recess"]
        _, target = field.sample(xyz[idx, :2], recess)
        tone = pp.sample_rgb(texture, *(uv[idx] * texture.shape[1::-1]).T)
        # Protect hair and eyebrows. Shallow sockets keep the lower cheek.
        fade = (
            ramp((2.2 - np.hypot(x, y)) / 0.69)
            * ramp((z + 1) / 0.46)
            * ramp((2.8 - z) / 0.9)
            * (recess + (1 - recess) * ramp((y + 0.08) / 0.63))
            * ramp((100 - np.linalg.norm(tone - eye["skin"], axis=1)) / 30)
            * ramp((-normals[idx, 2] + 0.22) / 0.4)
        )
        fitted = _unit(_mix(normals[idx], target, fade))
        normals[idx] = _guard(normals[idx], fitted, recess, lid=False)


def shade_lids(shapes, eye, upper, field):
    """Evaluate normals per morph. glTF colours stay on the rest shape."""
    recess = eye["recess"]
    result = []
    for pos, normal, color, triangles in shapes:
        xy = pos[:, :2] / eye["half_width"]
        x, y = xy.T
        r = np.hypot(x, y)
        rgb, target = field.sample(xy, recess)
        fade = recess + (1 - recess) * ramp((y + 0.08) / 0.63)
        if not result:
            if recess:
                coords = _HALF + xy * [_SCALE, -_SCALE]
                source = cv.remap(
                    field.rgb, coords.astype("f")[:, None], None, cv.INTER_LINEAR
                )[:, 0]
                match = ramp((68 - np.linalg.norm(source - rgb, axis=1)) / 46)
                rgb = _mix(rgb, source, match * ramp((r - 0.92) / 0.36))
            weight = fade * ramp((r - 0.25) / 0.85)
            if upper:
                # Preserve the measured stroke up to the outer corner.
                stop = 3 * 97
                weight[:stop] *= recess * ramp((abs(x[:stop]) - 1.08) / 0.15)
            color = _mix(color, (rgb / 255) ** 2.2, weight)
        smooth = _unit(_mix(normal, target, 0.72 + 0.28 * ramp((r - 0.2) / 0.7)))
        fitted = _unit(_mix(normal, smooth, fade))
        result.append((pos, _guard(normal, fitted, recess, lid=True), color, triangles))
    return result


def _lash_texels(points, rgb, skin, outward, aspect):
    x, y, z = points.T
    x = x * outward
    y = y / aspect
    # Iris and lateral strokes only. Protect the brow, nose and hair.
    core = np.hypot(x / 1.4, np.where(y > 0, y / 1.05, y / 1.58)) < 1
    wing = (x > 1.05) & (x < 2.40) & (y > -0.50) & (y < 1.25)
    light = rgb.mean(axis=1)
    skin_light = float(np.mean(skin))
    return (
        (core | wing)
        & (z > -0.8)
        & (z < 2.55)
        & (light < min(126, skin_light * 0.82))
        & (rgb.max(axis=1) < skin[0] * 0.90)
    )


def clean_lashes(texture, vertices, faces, uv, eyes):
    """Resurface baked marks on the scan, never on a moving lash or iris."""
    selected = [e for e in eyes if e.get("joined_lash") and e.get("raised_lash")]
    if not selected or max(texture.shape[:2]) > 4096:
        return None
    result = texture.copy()
    size = texture.shape[:2]
    pixels = uv * size[::-1]
    # Exclude all unrelated UV islands, including ones in the padding
    # radius. Skip overlapping UVs instead of painting across body parts.
    local = np.zeros(len(faces), bool)
    for eye in selected:
        xyz = (vertices - eye["center"]) / eye["half_width"]
        near = (abs(xyz) < [2.6, 1.85, 2.85]).all(axis=1)
        local |= near[faces].all(axis=1)
    if not local.any():
        return None
    protected, weights = pp.rasterize(
        pixels[faces[~local]], np.ones((int((~local).sum()), 3)), size
    )
    protected = protected >= 0
    del weights
    changed = False
    for eye in selected:
        width = eye["half_width"]
        xyz = (vertices - eye["center"]) / width
        near = (abs(xyz) < [2.6, 1.85, 2.85]).all(axis=1)
        region = faces[near[faces].all(axis=1)]
        if not len(region):
            continue
        ids, weights = pp.rasterize(pixels[region], 3 + xyz[region, 2], size)
        i, j = np.nonzero((ids >= 0) & ~protected)
        points = (xyz[region[ids[i, j]]] * weights[i, j, :, None]).sum(axis=1)
        target = _lash_texels(
            points,
            texture[i, j],
            eye["skin"],
            np.sign(eye["center"][0]),
            eye["half_height"] / width,
        )
        if not target.any():
            continue
        seed = np.zeros(size, "u1")
        seed[i[target], j[target]] = 1
        radius = max(1, min(4, round(min(size) / 680)))
        kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
        # Extend by a small gutter for texture filtering across chart edges.
        dilated = cv.dilate(seed, kernel).astype(bool)
        y, x = np.nonzero(dilated & ~protected)
        rgb = texture[y, x]
        alpha = ramp((np.mean(eye["skin"]) * 0.97 - rgb.mean(1)) / 30)
        result[y, x] = np.rint(_mix(rgb, np.array(eye["skin"]), alpha))
        eye["static_lash_texels"] = int(target.sum())
        changed = True
    return result if changed else None


def protect_lid_tone(colors, skin):
    """Limit desaturated brow pigment carried into a closing upper lid.

    Leave all lash rows, the pinned perimeter and ordinary folds alone.
    The colour stream is fixed across all glTF morphs.
    """
    rgb = np.clip(colors, 0, 1) ** (1 / 2.2) * 255
    row, col = np.divmod(np.arange(len(rgb)), 97)
    middle = (row >= 3) & (row <= 10) & (abs(col - 48) <= 10)
    centre = np.median(rgb[middle], axis=0)
    skin = np.asarray(skin, float)
    # A dark lid alone is insufficient evidence. Require a loss of
    # chroma relative to the cheek as well.
    chroma = np.ptp(skin) - np.ptp(centre)
    if chroma < 24 or skin.mean() - centre.mean() < 12:
        return colors
    weight = (
        ramp((row - 2) / 2)
        * ramp((21 - row) / 8)
        * ramp((38 - abs(col - 48)) / 16)
        * ramp((skin.mean() - rgb.mean(axis=1) - 3) / 18)
        * ramp((np.ptp(skin) - np.ptp(rgb, axis=1) - 10) / 26)
    )
    result = colors.copy()
    active = weight > 0
    result[active] = (_mix(rgb[active], skin, weight[active] * 0.94) / 255) ** 2.2
    return result
