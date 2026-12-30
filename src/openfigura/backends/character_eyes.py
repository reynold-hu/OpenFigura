"""Fit articulated globes and paired lid surfaces to frontal scan UV evidence."""

import io

import cv2 as cv
import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from openfigura._vendor import photo_paint as pp
from openfigura.backends import fullbody as fb


def eye_pair(rgb):
    y, x = np.indices(rgb.shape[:2])
    roi = (abs(x - 512) < 370) & (y > 490) & (y < 775)
    mask = (roi & (rgb.mean(2) < 85)).astype("u1")
    clean = cv.morphologyEx(
        mask, cv.MORPH_OPEN, cv.getStructuringElement(cv.MORPH_ELLIPSE, (27, 27))
    )
    _, _, stats, centers = cv.connectedComponentsWithStats(clean)
    candidates = []
    for rect, c in zip(stats[1:], centers[1:]):
        x, y, w, h, area = rect
        if (
            25 <= w <= 150
            and 26 <= h <= 155
            and 505 < y
            and y + h < 765
            and 0.45 < w / h < 2
            and area > 850
        ):
            candidates.append((c, w, h))
    pairs = [
        (a, b)
        for a in candidates
        for b in candidates
        if a[0][0] < 430
        and b[0][0] > 590
        and abs(a[0][1] - b[0][1]) < 45
        and 0.48 < a[1] / b[1] < 2.1
        and 0.5 < a[2] / b[2] < 2
        and 205 < b[0][0] - a[0][0] < 520
    ]
    if len(pairs) != 1:
        raise ValueError("Expected one visible pair of dark eye contours")
    return pairs[0]


def raised_lash(rgb, depth, x, y):
    """Look for a dark lateral extension near the iris depth in eye units."""
    outer = (x > 1.2) & (x < 2.0) & (y > 0.12) & (y < 0.90)
    wing = outer & (np.abs(depth) < 0.30) & (rgb.max(2) < 65)
    cheek = (x > 1.2) & (x < 2.0) & (y > -0.48) & (y < 0) & np.isfinite(depth)
    return bool(
        wing.sum() > 0.25 * outer.sum()
        and cheek.any()
        and np.median(depth[cheek]) > np.median(depth[wing]) + 0.34
        and wing.any(0).sum() > 0.65 * outer.any(0).sum()
    )


def locate(doc, blob, points, faces, uv, neck, *, source=None):
    if source is None:
        return []
    index = pp.base_colour_image_index(doc)
    view = doc["bufferViews"][doc["images"][index]["bufferView"]]
    start = view.get("byteOffset", 0)
    tex = np.asarray(
        Image.open(io.BytesIO(blob[start : start + view["byteLength"]])).convert("RGB")
    )
    scale = 900 / (1 - neck)
    px = np.column_stack((512 + points[:, 0] * scale, (1 - points[:, 1]) * scale))
    tri = faces[(px[faces, 1].min(1) < 1024)]
    ids, bary = pp.rasterize(px[tri], 1 + points[tri, 2], (1024, 1024))
    ok = ids >= 0
    corners = tri[ids[ok]]
    coords = (uv[corners] * bary[ok, :, None]).sum(1) * tex.shape[1::-1]
    rgb = np.full((1024, 1024, 3), 210, "u1")
    rgb[ok] = pp.sample_rgb(tex, *coords.T)
    depth = np.full(ok.shape, np.nan)
    depth[ok] = (points[corners, 2] * bary[ok]).sum(1)
    pair = eye_pair(rgb)
    spacing = pair[1][0][0] - pair[0][0][0]
    refs = source_pair(source, spacing / scale, neck)
    if max(abs(c[0] - 512) for c, _, _ in pair) > spacing * 0.75:
        raise ValueError("Face is not frontal")
    eyes = []
    for (c, w, h), ref in zip(pair, refs):
        unit = spacing / ref["source_spacing"]
        width = ref["source_half_width"] * unit
        height = ref["source_half_height"] * unit
        stylized = height / width > 0.7
        if not (0.18 < height / width < 1.32 and 0.10 < width / spacing < 0.29):
            raise ValueError("Unsupported eye proportions")
        x, y = np.rint(c).astype(int)
        z = np.median(depth[y - 8 : y + 9, x - 8 : x + 9])
        if not np.isfinite(z):
            raise ValueError("Missing eye depth")
        skin = rgb[y + int(height * 1.8) : y + int(height * 2.6), x - 20 : x + 20]
        eyes.append(
            {
                **ref,
                "center": [(c[0] - 512) / scale, 1 - c[1] / scale, float(z)],
                "skin": np.median(skin.reshape(-1, 3), 0).tolist(),
                "half_width": width / scale,
                "half_height": height / scale,
                "stylized": bool(stylized),
            }
        )
    if not any(e["stylized"] for e in eyes):
        mean = np.mean([item["skin"] for item in eyes], axis=0).tolist()
        for eye in eyes:
            eye["skin"] = mean
    for eye in eyes:
        width = eye["half_width"] * scale
        height = eye["half_height"] * scale
        cx, cy, _ = eye["center"]
        x = int(512 + cx * scale)
        y = int((1 - cy) * scale)
        # Preserve local complexion variation outside the moving margin.
        patch = rgb[y - 160 : y + 161, x - 160 : x + 161].copy()
        if patch.shape != (321, 321, 3):
            raise ValueError("Insufficient visible skin around the eye")
        sy, sx = np.indices((321, 321)) - 160
        local_depth = depth[y - 160 : y + 161, x - 160 : x + 161]
        eye["raised_lash"] = eye["stylized"] and raised_lash(
            patch,
            (local_depth - eye["center"][2]) * scale / width,
            sx * np.sign(cx) / width,
            -sy / height,
        )
        inside = (sx / (width * 1.26)) ** 2 + (sy / (height * 1.24)) ** 2 < 1
        mask = (inside | (patch.mean(2) < 112)).astype("u1")
        patch = cv.inpaint(patch, mask, 5, cv.INPAINT_TELEA)
        eye["surround"] = cv.GaussianBlur(patch, (19, 19), 4)
        eye["pixels"] = width
    return eyes


def lid_curves(block, cx, cy, half):
    """Trace the lash in source pixels. Return endpoints shared by both lids.

    The aperture ends before the thin lash tips. Sample on the actual
    mesh grid so a long outer stroke can continue past the iris.
    """
    h, w = block.shape
    axis = np.linspace(-1.9, 1.9, 97)
    column = cx - axis * half
    xs = np.arange(w)
    first = block.argmax(0)
    last = h - 1 - block[::-1].argmax(0)
    runs = block.sum(0)
    core = runs > 0.53 * h
    thin = runs[~core & (runs > 0)]
    line = float(np.median(thin)) if len(thin) else 1.0

    def smooth(a):
        return cv.GaussianBlur(np.asarray(a, float)[None, :], (11, 1), 1.8).ravel()

    # Use the measured edge on either side of the iris, interpolating
    # stroke width over the dark central area where iris and lash merge.
    band = np.where(core, line, np.minimum(runs, 1.35 * line))
    thickness = smooth(np.interp(column, xs, band, left=0, right=0))
    edge = smooth(np.interp(column, xs, first))
    top = cy - edge - 0.51 * thickness
    lower = cy - smooth(np.interp(column, xs[core], last[core]))
    # Keep the aperture wide enough for the iris even on the short side
    # of a stylized eye. Close it gradually towards the original lash tip.
    left, right = xs[core][[0, -1]]
    if h / w > 0.7:
        extent = np.where(column < cx, cx - left, right - cx)
        margin = half * 0.12
        distance = np.where(column < cx, column, w - 1 - column)
        outer = np.where(column < cx, left, w - 1 - right)
        radius = extent + np.clip(outer * 0.50, margin, half * 0.34)
        arc = np.sqrt(np.maximum(0, 1 - ((column - cx) / radius) ** 2))
        lower = -0.49 * h * arc
        aperture = fb.ramp((radius - np.abs(column - cx)) / (0.18 * half))
        aperture = np.maximum(
            aperture, fb.ramp((distance + margin) / (0.28 * half)) * 0.12
        )
    else:
        # Lower rim continues across the sclera to the outer canthus.
        lower = np.minimum(lower, -0.32 * h)
        aperture = fb.ramp(np.minimum(column, w - 1 - column) / (0.20 * w))
    lower = top - np.maximum(top - lower, 0) * aperture
    # The hidden closure is an approximation. Smooth over the whole
    # aperture instead of fitting the pigment edge of the pupil.
    seam = cv.GaussianBlur((0.36 * top + 0.64 * lower)[None, :], (43, 1), 8.0).ravel()
    # Eyelids can travel together at the lash extension. Carry the
    # measured inner corner into the closed pose without a sharp hook.
    if h / w > 0.7:
        seam *= 0.74
    return np.stack((top, lower, seam, thickness)) / (h * 0.5)


def source_pair(source, expected_spacing, neck):
    """Match the same full-length front view, measuring each eye independently."""
    rgba = np.asarray(Image.open(source).convert("RGBA"))
    rgb = rgba[:, :, :3]
    opaque = rgba[:, :, 3] > 128
    fg = opaque if not opaque.all() else rgb.min(2) < 190
    rows, cols = np.nonzero(fg)
    if len(rows) < 100:
        raise ValueError("Missing portrait foreground")
    height = float(np.ptp(rows))
    estimate = height * expected_spacing
    middle = (cols.max() + float(cols.min())) / 2
    candidates = []
    count, labels, stats, centers = cv.connectedComponentsWithStats(
        ((rgb.mean(2) < 85) & opaque).astype("u1")
    )
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        cx, cy = centers[i]
        if (
            not 0.22 * estimate < w < 0.8 * estimate
            or not 0.21 < h / w < 1.45
            or min(w, h) < 9
            or area < 50
            or abs(cx - middle) > 0.95 * estimate
            or abs((cy - rows.min()) / height - (1 - neck) * 0.7)
            > 0.12 * (1 - neck) + 0.028
        ):
            continue
        block = labels[y : y + h, x : x + w] == i
        # The thin outer stroke is an eyelash. The thicker vertical runs
        # anchor the iris even if a catchlight interrupts the dark pupil.
        wide = np.flatnonzero(block.sum(0) > 0.53 * h)
        if len(wide) < w * 0.23:
            continue
        axis = x + (wide[0] + wide[-1]) * 0.5
        candidates.append(
            (axis, y + (h - 1) * 0.5, int(w), int(h), int(x), int(y), block)
        )
    pairs = [
        (a, b)
        for a in candidates
        for b in candidates
        if a[0] < middle < b[0]
        and 0.67 * estimate < b[0] - a[0] < 1.38 * estimate
        and abs(a[1] - b[1]) < 0.18 * estimate
        and 0.7 < a[2] / b[2] < 1.42
        and 0.65 < a[3] / b[3] < 1.55
    ]
    if len(pairs) != 1:
        raise ValueError("Uncertain source eye pairing")
    left, right = pairs[0]
    separation = float(right[0] - left[0])
    samples = []
    # The OpenFigura frontal camera faces -Y in Blender. Its horizontal
    # screen axis is opposite to the GLB's X axis.
    for cx, cy, w, h, x, y, block in (right, left):
        size = max(w, h)
        u, v = np.rint([cx, cy]).astype(int)
        patch = rgb[v - size : v + size + 1, u - size : u + size + 1].copy()
        if (
            patch.shape != (2 * size + 1, 2 * size + 1, 3)
            or not opaque[v - size : v + size + 1, u - size : u + size + 1].all()
        ):
            raise ValueError("Source eyes are clipped")
        core = block.sum(0) > 0.53 * h
        line = np.median(block.sum(0)[~core]) if (~core).any() else 1.0
        half = (w - line) * 0.5
        if half <= 0:
            raise ValueError("Uncertain source lash width")
        contour = lid_curves(block, cx - x, cy - y, half)
        # The globe rotates, the lash belongs to the lid. Estimate the
        # exposed sclera from the more neutral of the two lateral regions.
        yy, xx = np.indices(patch.shape[:2]) - size
        iris_x = (np.ptp(np.flatnonzero(core)) + 1) * 0.5
        lateral = (abs(xx) > iris_x) & (abs(xx) < half * 1.02) & (abs(yy) < h * 0.24)
        if not lateral.any():
            raise ValueError("Insufficient lateral eye samples")
        sides = patch[lateral].astype(float)
        neutral = sides.mean(1) - np.ptp(sides, axis=1)
        sclera = np.median(sides[neutral >= np.percentile(neutral, 80)], axis=0)
        # Retain the photographed interior. Fill only the unsupported
        # periphery that would otherwise rotate an eyelash onto the iris.
        ellipse = np.hypot(xx / (iris_x + 0.5), yy / (h * 0.55))
        mix = fb.ramp((ellipse - 0.91) / 0.16)
        patch = np.rint(
            patch * (1 - mix[:, :, None]) + sclera * mix[:, :, None]
        ).astype("u1")
        samples.append(
            {
                "source_box": [x, y, w, h],
                "source_center": [int(u), int(v)],
                "source_spacing": separation,
                "source_half_width": float(half),
                "source_half_height": h * 0.5,
                "patch": patch,
                "contour": contour,
                "lash": np.median(rgb[y : y + h, x : x + w][block], axis=0),
            }
        )
    return samples


def _linear(color):
    return (np.asarray(color) / 255.0) ** 2.2


def _globe(radius, iris, patch):
    # Sample the visible cap from the actual input, including original
    # iris shading and catchlights. No analytic pupil or reflection marks.
    if not 0 < iris < radius * 0.96:
        raise ValueError("Unsupported eye sampling radius")
    a = np.arcsin(iris / radius)
    rings = np.r_[
        np.linspace(0.003, a * 1.16, 48),
        np.linspace(a * 1.16 + 0.02, np.pi - 0.025, 48),
    ]
    phi = np.arange(96) * 2 * np.pi / 96
    x = np.sin(rings[:, None]) * np.cos(phi)
    y = np.sin(rings[:, None]) * np.sin(phi)
    z = -np.cos(rings[:, None]) + 0 * x
    n = np.stack((x, y, z), axis=-1).reshape(-1, 3)
    n = np.vstack((n, [0, 0, -1], [0, 0, 1]))
    mid = (patch.shape[0] - 1) / 2
    coords = mid - n[:, :2] * radius / iris * mid * 0.5
    color = cv.remap(
        patch,
        coords.astype("f").reshape(-1, 1, 2),
        None,
        cv.INTER_LINEAR,
        borderMode=cv.BORDER_REPLICATE,
    )[:, 0]
    tri = []
    for i in range(len(rings)):
        for j in range(96):
            k = i * 96 + j
            l = i * 96 + (j + 1) % 96
            if i:
                tri.extend(((k - 96, l - 96, k), (l - 96, l, k)))
            else:
                tri.append((len(n) - 2, l, k))
            if i == len(rings) - 1:
                tri.append((k, l, len(n) - 1))
    return radius * n, n, _linear(color), tri


def _lid(
    radius,
    width,
    height,
    skin,
    upper,
    stylized,
    closure,
    surround=None,
    pixels=None,
    contour=None,
    lash=None,
):
    """Latitudinal strips fitted to the globe, with a shared closing margin."""
    u, p = np.meshgrid(np.linspace(-1, 1, 97), np.linspace(0, 1, 29))
    x = u * width * 1.9
    if contour is None:
        raise ValueError("Measured lid profile required")
    margin = height * contour[int(not upper)]
    seam = height * contour[2]
    edge = margin * (1 - closure) + seam * closure
    # Move the lash with the upper lid, thinning it during closure.
    extent = (1 if upper else -1) * width * 1.9
    if upper:
        thick = height * contour[3] * (1 - 0.45 * closure)
        band = np.minimum(0.68 * thick, 0.46 * (extent - edge))
        band = np.maximum(band, 0.025 * width)
        y = (
            edge
            + np.minimum(p * 14, 1) * band
            + np.maximum(0, (p * 14 - 1) / 13) * (extent - edge - band)
        )
    else:
        y = edge + p * (extent - edge)
    # Both eyelid edges follow the same sphere even when the lid is closed.
    z = -np.sqrt(np.maximum(0, (radius * 1.055) ** 2 - x * x - y * y))
    z -= 0.025 * width * (1 - p) ** 5
    # Soft peripheral rim burying the old paint without a vertical cliff.
    r = np.hypot(x / width, y / width)
    z = np.minimum(z, -width * (radius / width - 0.09 - 0.29 * r * r))
    if not stylized:
        z += width * 0.45 * fb.ramp((r - 1.25) / 0.6)
    else:
        z += width * 0.45 * fb.ramp((r - 1.36) / 0.54)
    xyz = np.stack([x, y, z], axis=-1)
    dx = np.gradient(xyz, axis=1)
    dy = np.gradient(xyz, axis=0)
    normals = np.cross(dy, dx) * (1 if upper else -1)
    normals /= np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-9)
    normals[np.linalg.norm(normals, axis=2) < 0.01] = [0, 0, -1]
    color = np.broadcast_to(skin, xyz.shape).copy().astype(float)
    color *= 1 - 0.03 * np.exp(-p[:, :, None] * 4)
    if not stylized:
        color *= 1 - 0.07 * np.exp(-p[:, :, None] * 5)
    if surround is not None:
        coords = np.stack((160 + x / width * pixels, 160 - y / width * pixels), axis=2)
        sampled = cv.remap(
            surround,
            coords.astype("f"),
            None,
            cv.INTER_LINEAR,
            borderMode=cv.BORDER_REPLICATE,
        )
        blend = fb.ramp((np.hypot(x / width, y / height) - 0.54) / 0.57)[:, :, None]
        color = color * (1 - blend) + sampled * blend
    if upper and lash is not None:
        opacity = fb.ramp(contour[3] * height / (width * 0.11))
        for index, amount in [(0, 1.0), (1, 1.0), (2, 0.42)]:
            color[index] += (lash - color[index]) * (opacity * amount)[:, None]
    tri = []
    for k in range(x.size - x.shape[1]):
        if (k + 1) % x.shape[1]:
            n = k + x.shape[1]
            tri.extend(((k, n, n + 1), (k, n + 1, k + 1)))
    if not upper:
        tri = [t[::-1] for t in tri]
    return (
        xyz.reshape(-1, 3),
        normals.reshape(-1, 3),
        _linear(color.reshape(-1, 3)),
        tri,
    )


def attach(doc, buf, eyes, origin, height, head):
    def add(arr, kind, component=5126, bounds=False, target=None):
        arr = np.ascontiguousarray(arr, "<f4" if component == 5126 else "<u4")
        view = {"buffer": 0, "byteOffset": len(buf), "byteLength": arr.nbytes}
        if target:
            view["target"] = target
        doc["bufferViews"].append(view)
        buf.extend(arr.tobytes())
        acc = {
            "bufferView": len(doc["bufferViews"]) - 1,
            "componentType": component,
            "count": len(arr),
            "type": kind,
        }
        if bounds:
            acc.update(min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist())
        doc["accessors"].append(acc)
        return len(doc["accessors"]) - 1

    clip = doc["animations"][0]
    headnode = doc["skins"][0]["joints"][4]
    mat = len(doc["materials"])
    for name, rough in [("Eye source", 0.42), ("Eyelids", 0.74)]:
        doc["materials"].append(
            {
                "name": name,
                "doubleSided": True,
                "pbrMetallicRoughness": {
                    "metallicFactor": 0.0,
                    "roughnessFactor": rough,
                },
            }
        )

    # The original iris already contains its highlight. Suppress the
    # duplicate dielectric reflection under studio lights.
    ext = "KHR_materials_specular"
    if ext not in doc.setdefault("extensionsUsed", []):
        doc["extensionsUsed"].append(ext)
    doc["materials"][mat]["extensions"] = {ext: {"specularFactor": 0.0}}

    def part(name, center, geometry, lids=None):
        v, n, c, f = geometry
        at = {
            "POSITION": add(v * height, "VEC3", bounds=True, target=34962),
            "NORMAL": add(n, "VEC3", target=34962),
            "COLOR_0": add(c, "VEC3", target=34962),
        }
        prim = {
            "attributes": at,
            "indices": add(np.ravel(f), "SCALAR", 5125, target=34963),
            "material": mat + int(lids is not None),
        }
        mesh = {"name": name, "primitives": [prim]}
        if lids:
            prim["targets"] = [
                {
                    "POSITION": add(
                        (p - v) * height, "VEC3", bounds=True, target=34962
                    ),
                    "NORMAL": add(q - n, "VEC3", target=34962),
                }
                for p, q, _, _ in lids
            ]
            mesh.update(
                weights=[0.0, 0.0], extras={"targetNames": ["HalfBlink", "Blink"]}
            )
        node = len(doc["nodes"])
        doc["nodes"][headnode].setdefault("children", []).append(node)
        doc["nodes"].append(
            {
                "name": name,
                "mesh": len(doc["meshes"]),
                "translation": (center * height + origin - head).tolist(),
            }
        )
        doc["meshes"].append(mesh)
        return node

    def animate(node, path, frames, values, kind):
        times = add((np.asarray(frames) / 24)[:, None], "SCALAR", bounds=True)
        clip["channels"].append(
            {"sampler": len(clip["samplers"]), "target": {"node": node, "path": path}}
        )
        clip["samplers"].append(
            {"input": times, "output": add(values, kind), "interpolation": "LINEAR"}
        )

    for eye, side in zip(eyes, ["L", "R"]):
        width = eye["half_width"]
        h = eye["half_height"]
        stylized = eye["stylized"]
        radius = width * (1.53 if stylized else 1.64)
        center = np.asarray(eye["center"]) + [0, 0, radius - width * 0.025]
        ball = part(
            "Eye." + side,
            center,
            _globe(
                radius,
                max(eye["source_box"][2:]) * 0.5 * width / eye["source_half_width"],
                eye.pop("patch"),
            ),
        )
        times = [0, 9, 15, 32, 39, 53, 60, 76, 86, 104, 114, 120]
        angles = [0, 0, 6, 6, -6, -6, 0, 0, 5, 5, 0, 0]
        animate(
            ball,
            "rotation",
            times,
            Rotation.from_euler("y", np.array(angles)[:, None], degrees=True).as_quat(),
            "VEC4",
        )
        surround = eye.pop("surround")
        contour, lash = eye.pop("contour"), eye.pop("lash")
        for upper in (True, False):
            shapes = [
                _lid(
                    radius,
                    width,
                    h,
                    eye["skin"],
                    upper,
                    stylized,
                    t,
                    surround,
                    eye["pixels"],
                    contour,
                    lash,
                )
                for t in (0, 0.5, 1)
            ]
            node = part(
                ("UpperLid." if upper else "LowerLid.") + side,
                center,
                shapes[0],
                shapes[1:],
            )
            frames = [
                0,
                21,
                22,
                23,
                25,
                27,
                29,
                61,
                62,
                63,
                65,
                67,
                69,
                96,
                97,
                98,
                100,
                102,
                104,
                120,
            ]
            values = np.array([0] + [0, 1, 2, 2, 1, 0] * 3 + [0])
            animate(
                node,
                "weights",
                frames,
                np.stack((values == 1, values == 2), axis=1).ravel(),
                "SCALAR",
            )
    doc["buffers"][0]["byteLength"] = len(buf)


def sockets(v, eyes):
    for eye in eyes:
        width, h = eye["half_width"], eye["half_height"]
        center = np.asarray(eye["center"])
        x, y, z = (v - center).T
        radial = np.sqrt((x / width) ** 2 + (y / max(h, width * 0.59)) ** 2)
        fade = fb.ramp((1.58 - radial) / 0.55) * fb.ramp(
            (width * 1.33 - z) / (0.33 * width)
        )
        # Form a shallow orbital cup. Bring the temple in front of the
        # peripheral sclera and recess the original painted pupil.
        r2 = (x / width) ** 2 + (y / width) ** 2
        target = (
            width * (0.32 + 0.22 * r2)
            if eye["stylized"]
            else width * (0.16 + 0.085 * r2)
        )
        if eye.get("raised_lash"):
            # A raised static lash can extend beyond the moving outer corner.
            # Blend its depth into the temple only along a measured long wing.
            outer = x * np.sign(center[0]) / width
            wing = fb.ramp((outer - 0.60) / 0.45) * fb.ramp((2.42 - outer) / 0.42)
            wing *= fb.ramp((y / h - 0.02) / 0.24) * fb.ramp((1.03 - y / h) / 0.23)
            wing *= fb.ramp((z / width + 0.40) / 0.21)
            wing *= fb.ramp((2.4 - z / width) / 0.9)
            fade = np.maximum(fade, wing)
            target = np.maximum(target, width * wing * (outer * 1.01 - 0.03))
        # Keep part of the measured depth to avoid flattening multiple skin layers.
        v[:, 2] += 0.92 * fade * (target - z)
