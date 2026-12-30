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
