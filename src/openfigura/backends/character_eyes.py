"""Fit articulated globes and paired lid surfaces to frontal scan UV evidence."""

import io

import cv2 as cv
import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from openfigura._vendor import photo_paint as pp
from openfigura.backends import fullbody as fb
from openfigura.backends import socket_shading


def eye_pair(rgb, kernel=27, *, detection=None):
    y, x = np.indices(rgb.shape[:2])
    brightness = rgb.mean(2)
    skin = np.percentile(brightness[465:690, 267:757], 75)
    dim = skin < 125
    roi = (abs(x - 512) < 370) & (y > (440 if dim else 490)) & (y < 775)
    mask = (roi & (brightness < min(85, skin * 0.65))).astype("u1")
    clean = cv.morphologyEx(
        mask,
        cv.MORPH_OPEN,
        cv.getStructuringElement(cv.MORPH_ELLIPSE, (kernel, kernel)),
    )
    _, _, stats, centers = cv.connectedComponentsWithStats(clean)
    candidates = []
    narrow = []
    for rect, c in zip(stats[1:], centers[1:]):
        x, y, w, h, area = rect
        if (
            25 <= w <= (200 if dim else 150)
            and 26 <= h <= 155
            and (455 if dim else 505) < y
            and y + h < 765
            and 0.45 < w / h < 2
            and area > 850
        ):
            candidates.append((c, w, h))
        elif (
            2.0 <= w / h <= 4.5
            and 26 <= h <= 65
            and w <= 190
            and 505 < y
            and y + h < 765
            and area > 850
        ):
            narrow.append((c, w, h))
    if len(narrow) == 2 and all(abs(c[0] - 512) > 300 for c, _, _ in candidates):
        candidates = narrow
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
    if not pairs and kernel == 27:
        return eye_pair(rgb, 15, detection=detection)
    if not pairs and kernel == 15:
        # A thick lash can join the iris to the outline. Only accept a
        # unique core that survives two larger openings at the same place.
        # Ambiguous pairs at any stage must still fail closed.
        core = eye_pair(rgb, 51)
        check = eye_pair(rgb, 63)
        if all(
            np.linalg.norm(a - b) < 0.10 * min(w, h)
            for (a, w, h), (b, _, _) in zip(core, check, strict=True)
        ):
            if detection is not None:
                detection["joined_lash"] = True
            return core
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


def _crease_map(source, spacing):
    light = cv.cvtColor(source, cv.COLOR_RGB2GRAY).astype("f")
    # A dark line against its immediate surroundings survives a change in
    # diffuse light. Discard broad lighting gradients and isolated speckle.
    sigma = max(1.2, spacing * 0.037)
    fine = cv.GaussianBlur(light, (0, 0), 0.65)
    dark = cv.GaussianBlur(fine, (0, 0), sigma) - fine
    contrast = np.clip((dark - 1.8) / 46.0, 0, 0.56)
    contrast *= fb.ramp((fine - 55) / 50)
    contrast = cv.GaussianBlur(contrast, (0, 0), max(0.85, 0.012 * spacing))
    return contrast, fine


def cheek_detail(source, eyes, vertices, normals, depth, scale, *, crease_map=None):
    """Project only visible skin microcontrast, centred on the measured eyes.

    Input image X runs opposite to the mesh. A neutral vertex gain leaves
    the atlas and all material channels outside the face unchanged.
    """
    gain = np.ones(len(vertices), "f")
    left, right = eyes
    spacing = right["center"][0] - left["center"][0]
    if spacing <= 0:
        raise ValueError("Invalid eye baseline")
    origin = np.mean([eye["center"] for eye in eyes], axis=0)
    dx, dy, _ = ((vertices - origin) / spacing).T
    keep = (abs(dx) < 1.06) & (dy < 0.99) & (dy > -1.13) & (normals[:, 2] < -0.3)
    ids = np.flatnonzero(keep)
    x, y, z = vertices[ids].T
    px = np.floor(512 + x * scale).astype(int)
    py = np.floor((1 - y) * scale).astype(int)
    ok = (px >= 0) & (px < depth.shape[1]) & (py >= 0) & (py < depth.shape[0])
    ids = ids[ok][
        abs(depth[py[ok], px[ok]] - z[ok]) < max(2.5 / scale, 0.013 * spacing)
    ]
    if not len(ids):
        return gain

    # Keep eye whites, lashes, lips, hair and nose out of the contrast pass.
    u = np.abs(dx[ids])
    v = -dy[ids]
    below = (
        fb.ramp((v - 0.078) / 0.09)
        * fb.ramp((0.39 - v) / 0.12)
        * fb.ramp((u - 0.22) / 0.11)
    )
    outer = (
        fb.ramp((u - 0.71) / 0.09)
        * fb.ramp((v + 0.14) / 0.11)
        * fb.ramp((0.33 - v) / 0.12)
    )
    fold = (
        fb.ramp((u - 0.14 - 0.19 * v) / 0.09)
        * fb.ramp((0.73 - u) / 0.19)
        * fb.ramp((v - 0.30) / 0.16)
        * fb.ramp((1.09 - v) / 0.24)
    )
    # Broad, evenly lit forehead and eye-corner creases are often lost
    # when resampling the portrait. Limit forehead transfer to flesh tones
    # so grey hair and eyebrows do not cast a second, painted shadow.
    forehead = (
        fb.ramp((-v - 0.40) / 0.13)
        * fb.ramp((0.94 + v) / 0.16)
        * fb.ramp((0.66 - u) / 0.22)
    )
    support = np.maximum.reduce([below, outer, fold]) * fb.ramp((1.04 - u) / 0.19)

    a, b = [np.asarray(e["source_center"]) for e in eyes]
    baseline = a - b
    axis = np.stack([baseline, [-baseline[1], baseline[0]]])
    xy = (a + b) * 0.5 + np.column_stack((-dx[ids], v)) @ axis
    contrast, fine = (
        crease_map
        if crease_map is not None
        else _crease_map(source, left["source_spacing"])
    )
    sampled = np.concatenate(
        [
            cv.remap(contrast, q.astype("f").reshape(-1, 1, 2), None, cv.INTER_LINEAR)[
                :, 0
            ]
            for q in np.array_split(xy, 1 + len(ids) // 24000)
        ]
    )
    if np.any(forehead):
        warm = source[:, :, 0].astype("f") - source[:, :, 2]
        skin = fb.ramp((warm - 10) / 14) * fb.ramp((fine - 130) / 42)
        zone = forehead > 0
        pixels = np.rint(xy[zone]).astype(int)
        ii, jj = pixels.T
        valid = (ii >= 0) & (ii < skin.shape[1]) & (jj >= 0) & (jj < skin.shape[0])
        support[np.flatnonzero(zone)[valid]] = (
            forehead[zone][valid] * skin[jj[valid], ii[valid]] * 0.80
        )
    support *= fb.ramp((-normals[ids, 2] - 0.30) / 0.42)
    gain[ids] -= support * np.minimum(0.58, sampled * 1.42)
    return gain


def apply_detail(doc, buf, prim, gain):
    """Store a normalized multiplier on the body without changing its UVs."""
    if "COLOR_0" in prim["attributes"]:
        raise ValueError("Existing body vertex colour")
    if not np.isfinite(gain).all() or gain.min() < 0 or gain.max() > 1:
        raise ValueError("Invalid face detail gain")
    pixels = np.full((len(gain), 4), 255, "u1")
    pixels[:, :3] = np.rint(255 * gain[:, None]).astype("u1")
    count = int((pixels[:, 0] < 255).sum())
    if count:
        prim["attributes"]["COLOR_0"] = len(doc["accessors"])
        doc["accessors"].append(
            {
                "bufferView": len(doc["bufferViews"]),
                "componentType": 5121,
                "count": len(gain),
                "normalized": True,
                "type": "VEC4",
            }
        )
        doc["bufferViews"].append(
            {
                "buffer": 0,
                "byteOffset": len(buf),
                "byteLength": pixels.nbytes,
                "target": 34962,
            }
        )
        buf.extend(pixels.tobytes())
    return count


def _basis(x, y):
    return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=-1)


def fit_skin(x, y, z, rgb, skin, ratio):
    """Fit local depth and RGB to an annulus of unobscured skin in eye units."""
    r = np.hypot(x, y / max(0.5, ratio))
    usable = (
        (r > 1.13)
        & (r < 2.1)
        & (abs(x) < 1.58)
        & (abs(y) < 1.64)
        & (z > -0.95)
        & (z < 2.1)
    )
    usable &= np.linalg.norm(rgb.astype(float) - skin, axis=2) < 62
    if usable.sum() < 90:
        return None
    design = _basis(x[usable], y[usable])
    obs = np.column_stack([z[usable], rgb[usable]])
    keep = np.ones(len(obs), bool)
    for _ in range(4):
        rows = design[keep]
        if not all(
            np.any(rows[:, i] * sign > 0.35) for i in (1, 2) for sign in (-1, 1)
        ):
            return None
        coefficients, _, rank, singular = np.linalg.lstsq(rows, obs[keep], rcond=None)
        if rank < 6 or singular[-1] < singular[0] * 0.001:
            return None
        residual = abs((design @ coefficients - obs)[:, 0])
        keep = residual <= max(1e-6, np.percentile(residual, 72))
    return coefficients


def _skin_surface(co, x, y):
    dx = co[1, 0] + 2 * x * co[3, 0] + y * co[4, 0]
    dy = co[2, 0] + 2 * y * co[5, 0] + x * co[4, 0]
    normal = np.stack([dx, dy, -np.ones_like(x)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    return normal


def blend_socket_normals(vertices, normals, eyes):
    """Share the fitted skin normal with the adjacent scan on deep sockets."""
    for eye in eyes:
        co = eye.get("skin_fit")
        if co is None:
            continue
        x, y, z = ((vertices - eye["center"]) / eye["half_width"]).T
        r = np.hypot(x, y / 0.90)
        sel = (r < 1.78) & (z < 2.4) & (z > -0.85) & (normals[:, 2] < 0)
        base = _skin_surface(co, x[sel], y[sel])
        amount = (
            fb.ramp((1.78 - r[sel]) / 0.57)
            * fb.ramp((z[sel] + 0.85) / 0.39)
            * fb.ramp((2.4 - z[sel]) / 0.72)
        )
        normals[sel] += (base - normals[sel]) * (0.46 * eye["recess"] * amount[:, None])


def stabilize_lids(shapes, eye, upper, contour=None):
    """Keep the outer rows fixed in head space and the inner stroke mobile."""
    width = eye["half_width"]
    ref = shapes[0][0].reshape(29, 97, 3)
    p = np.linspace(0, 1, len(ref))[:, None]
    fixed = np.maximum(
        fb.ramp((p - 0.08) / 0.65), fb.ramp((abs(ref[:, :, 0]) / width - 1.36) / 0.29)
    )
    if contour is not None:
        # An asymmetric, long lash can extend into the pinned side strip.
        # Where the measured lid edges start apart, both must reach the same
        # closed curve. Taper this correction away from the moving margin.
        aperture = contour[0] != contour[1]
        fixed[:, aperture] *= fb.ramp(p / 0.38)
    result = []
    co = eye.get("skin_fit")
    for v, n, c, tri in shapes:
        pos = v.reshape(ref.shape)
        pos = ref + (1 - fixed[:, :, None]) * (pos - ref)
        if co is not None:
            x, y, _ = (pos / width).transpose(2, 0, 1)
            r = np.hypot(x, y / 0.86)
            m = n.reshape(ref.shape).copy()
            weight = eye["recess"] * (0.13 + 0.42 * fb.ramp((r - 0.56) / 0.76))
            m += (_skin_surface(co, x, y) - m) * weight[:, :, None]
            m /= np.maximum(np.linalg.norm(m, axis=2, keepdims=True), 1e-8)
            n = m.reshape(-1, 3)
            if not result:
                # glTF colours are constant across morphs. Blend only at
                # the stationary perimeter and preserve the measured lash.
                rgb = _basis(x, y) @ co[:, 1:]
                xy = np.stack(
                    [160 + x * eye["pixels"], 160 - y * eye["pixels"]], axis=2
                )
                sampled = cv.remap(
                    eye["surround"],
                    xy.astype("f"),
                    None,
                    cv.INTER_LINEAR,
                    borderMode=cv.BORDER_REPLICATE,
                )
                edge = fb.ramp((r - 0.63) / 0.7) * fb.ramp((p - 0.03) / 0.38)
                rgb += edge[:, :, None] * np.clip(sampled - rgb, -26, 26)
                lift = fb.ramp((-y - 0.12) / 0.85)[:, :, None]
                rgb += lift * (8 + 0.08 * (np.mean(eye["skin"]) - rgb))
                tint = _linear(np.clip(rgb, 0, 255)).reshape(-1, 3)
                if upper:
                    tint[: 3 * ref.shape[1]] = c[: 3 * ref.shape[1]]
                c = c + eye["recess"] * (tint - c)
        if not result and "crease_map" in eye:
            # The independent lids conceal the original scan. Carry skin
            # detail onto the exposed rim without copying the iris or lash.
            x, y, _ = (ref / width).transpose(2, 0, 1)
            uv = eye["source_center"] - eye["source_half_width"] * np.stack(
                [x, y], axis=2
            )
            stroke = cv.remap(eye["crease_map"], uv.astype("f"), None, cv.INTER_LINEAR)
            outward = x * np.sign(eye["center"][0])
            edge = fb.ramp((outward - 0.94) / 0.26)
            below = fb.ramp((-y - eye["half_height"] / width * 1.1) / 0.25)
            support = np.maximum(edge, below) * fb.ramp((p - 0.08) / 0.19)
            support *= fb.ramp((0.68 - y) / 0.22)
            c = c * (1 - np.minimum(0.50, stroke * 1.65) * support).reshape(-1, 1)
        result.append((pos.reshape(-1, 3), n, c, tri))
    return result


def texture_rgb(doc, blob):
    index = pp.base_colour_image_index(doc)
    view = doc["bufferViews"][doc["images"][index]["bufferView"]]
    start = view.get("byteOffset", 0)
    return np.asarray(
        Image.open(io.BytesIO(blob[start : start + view["byteLength"]])).convert("RGB")
    )


def locate(
    doc,
    blob,
    points,
    faces,
    uv,
    neck,
    *,
    source=None,
    normals=None,
    detail=None,
    texture=None,
):
    if source is None:
        return []
    tex = texture_rgb(doc, blob) if texture is None else texture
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
    field = np.zeros_like(rgb, dtype="f")
    if normals is not None:
        field[ok] = (normals[corners] * bary[ok, :, None]).sum(1)
    detection = {}
    pair = eye_pair(rgb, detection=detection)
    spacing = pair[1][0][0] - pair[0][0][0]
    refs = source_pair(
        source,
        spacing / scale,
        neck,
        expected_rows=tuple(c[1] / scale for c, _, _ in reversed(pair)),
    )
    if any(w / h >= 2 for _, w, h in pair) and any(
        r["source_half_height"] / r["source_half_width"] > 0.53 for r in refs
    ):
        raise ValueError("Unconfirmed narrow eye pair")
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
                **detection,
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
        outward = sx * np.sign(cx) / width
        side = (
            (outward > 1.20)
            & (outward < 1.48)
            & (abs(sy) < height * 0.54)
            & np.isfinite(local_depth)
        )
        recess = (local_depth - eye["center"][2]) * scale / width
        eye["temple_depth"] = float(np.median(recess[side])) if side.any() else 0.0
        eye["skin_fit"] = None
        if eye["stylized"]:
            eye["skin_fit"] = fit_skin(
                sx / width, -sy / width, recess, patch, eye["skin"], height / width
            )
        eye["raised_lash"] = eye["stylized"] and raised_lash(
            patch,
            (local_depth - eye["center"][2]) * scale / width,
            sx * np.sign(cx) / width,
            -sy / height,
        )
        inside = (sx / (width * 1.26)) ** 2 + (sy / (height * 1.24)) ** 2 < 1
        brightness = np.mean(eye["skin"])
        mask = (inside | (patch.mean(2) < min(112, brightness * 0.66))).astype("u1")
        eye["face_normals"] = None
        if normals is not None:
            # Use intact skin. Keep hair, scan shadows
            # and the former iris out of the transition around the new socket.
            tile = field[y - 160 : y + 161, x - 160 : x + 161].copy()
            valid = (mask == 0) & (tile[:, :, 2] < -0.20) & np.isfinite(local_depth)
            # Fit the low-frequency surface across the aperture. Masked
            # averages alone can flip direction when the lid moves past
            # a hair edge, casting an artificial shadow under the brow.
            coords = np.stack([sx / width, -sy / width, np.ones_like(sx)], axis=-1)
            valid &= (np.hypot(sx, sy) < 2 * width) & (
                np.abs(local_depth - eye["center"][2]) < 1.15 * eye["half_width"]
            )
            if valid.sum() > 50:
                a = coords[valid]
                b = tile[valid]
                coeff = np.linalg.lstsq(a, b, rcond=None)[0]
                resid = np.linalg.norm(a @ coeff - b, axis=1)
                keep = resid <= np.percentile(resid, 72)
                coeff = np.linalg.lstsq(a[keep], b[keep], rcond=None)[0]
                smooth = coords @ coeff
                smooth[:, :, 2] = np.minimum(smooth[:, :, 2], -0.40)
                eye["face_normals"] = (
                    smooth / np.linalg.norm(smooth, axis=2, keepdims=True)
                ).astype("f")
        patch = cv.inpaint(patch, mask, 5, cv.INPAINT_TELEA)

        eye["surround"] = cv.GaussianBlur(patch, (19, 19), 4)
        eye["pixels"] = width
    if (
        detail is not None
        and normals is not None
        and not any(e["stylized"] for e in eyes)
    ):
        source_rgb = np.asarray(Image.open(source).convert("RGB"))
        creases, fine = _crease_map(source_rgb, eyes[0]["source_spacing"])
        detail[:] = cheek_detail(
            source_rgb, eyes, points, normals, depth, scale, crease_map=(creases, fine)
        )
        visible = creases * fb.ramp((fine - 90) / 48)
        for eye in eyes:
            eye["crease_map"] = visible
    for eye in eyes:
        eye["recess"] = 0.0
    if eyes[0]["stylized"] == eyes[1]["stylized"]:
        strength = float(
            fb.ramp((np.mean([e["temple_depth"] for e in eyes]) - 1.0) / 0.50)
        )
        for eye in eyes:
            eye["recess"] = strength
    for eye in eyes:
        if not eye.get("recess"):
            eye["skin_fit"] = None
        eye["fitted_skin"] = eye["skin_fit"] is not None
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
    if h / w > 0.7 or h / (2 * half) > 0.7:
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


def _source_extent(block, line, separation):
    """Exclude wispy stroke tips from oversized sockets, keeping the full lash."""
    half = (block.shape[1] - line) * 0.5
    if half >= 0.29 * separation:
        # Only trim the margins supported by less than a typical stroke.
        # Do not shrink a genuinely wide eye to fit the ratio gate.
        solid = np.flatnonzero(block.sum(0) >= line)
        if len(solid):
            half = (solid[-1] - solid[0] + 1 - line) * 0.5
    return float(half)


def source_pair(source, expected_spacing, neck, *, expected_rows=None):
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
    crop = rgb[
        max(0, int(rows.min() + height * (1 - neck) * 0.48)) : int(
            rows.min() + height * (1 - neck) * 0.82
        ),
        max(0, int(middle - estimate)) : int(middle + estimate),
    ]
    if not crop.size:
        raise ValueError("Missing source eye region")
    # Shadows can connect brows and lids on darker skin. Bound the
    # luminance cutoff by a local reference, preserving bright faces.
    threshold = min(85.0, float(np.percentile(crop.mean(2), 75)) * 0.50)
    candidates = []
    count, labels, stats, centers = cv.connectedComponentsWithStats(
        ((rgb.mean(2) < threshold) & opaque).astype("u1")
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
    # A heavy brow and a narrow eye can each form a bilateral pair.
    # Resolve only when the projected scan independently supports both
    # source rows within a fraction of one interocular distance.
    if len(pairs) > 1 and expected_rows is not None:
        predicted = rows.min() + height * np.asarray(expected_rows)
        pairs = [
            pair
            for pair in pairs
            if np.max(np.abs(np.array([c[1] for c in pair]) - predicted))
            < 0.10 * estimate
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
            or not opaque[y : y + h, x : x + w].all()
        ):
            raise ValueError("Source eyes are clipped")
        core = block.sum(0) > 0.53 * h
        line = np.median(block.sum(0)[~core]) if (~core).any() else 1.0
        half = _source_extent(block, line, separation)
        if half <= 0:
            raise ValueError("Uncertain source lash width")
        contour = lid_curves(block, cx - x, cy - y, half)
        # The globe rotates, the lash belongs to the lid. Estimate the
        # exposed sclera from the more neutral of the two lateral regions.
        yy, xx = np.indices(patch.shape[:2]) - size
        iris_x = (np.ptp(np.flatnonzero(core)) + 1) * 0.5
        lateral = (abs(xx) > iris_x) & (abs(xx) < half * 1.02) & (abs(yy) < h * 0.24)
        if (
            not lateral.any()
            or not opaque[v - size : v + size + 1, u - size : u + size + 1][
                lateral
            ].all()
        ):
            raise ValueError("Insufficient lateral eye samples")
        sides = patch[lateral].astype(float)
        neutral = sides.mean(1) - np.ptp(sides, axis=1)
        sclera = np.median(sides[neutral >= np.percentile(neutral, 80)], axis=0)
        # Retain the photographed interior. Fill only the unsupported
        # periphery that would otherwise rotate an eyelash onto the iris.
        ellipse = np.hypot(xx / (iris_x + 0.5), yy / (h * 0.55))
        mix = fb.ramp((ellipse - 0.91) / 0.16)
        if not opaque[v - size : v + size + 1, u - size : u + size + 1][mix < 1].all():
            raise ValueError("Source eyes are clipped")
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
    face_normals=None,
    slope=0,
    rim=0,
):
    """Latitudinal strips fitted to the globe, with a shared closing margin."""
    u, p = np.meshgrid(np.linspace(-1, 1, 97), np.linspace(0, 1, 29))
    x = u * width * 1.9
    if contour is None:
        raise ValueError("Measured lid profile required")
    margin = height * contour[int(not upper)]
    if slope:
        # Smooth the noisy hair-like stroke and keep it away from the iris.
        margin = (
            margin * (1 - abs(slope))
            + abs(slope) * cv.GaussianBlur(margin[None], (21, 1), 4.0).ravel()
        )
        # Keep the opening strictly within the mobile iris region.
        tap = fb.ramp((1.01 - np.abs(x / width)) / 0.36)
        margin = margin + (height * contour[2] - margin) * (1 - tap) * abs(slope)
    seam = height * contour[2]
    if slope:
        # Preserve the measured tilt, using the broader fold as the closure.
        smooth = cv.GaussianBlur(seam[None], (35, 1), 8).ravel()
        seam = seam * (1 - abs(slope)) + abs(slope) * smooth
    edge = margin * (1 - closure) + seam * closure
    # Move the lash with the upper lid, thinning it during closure.
    extent = (1 if upper else -1) * width * 1.9
    if upper:
        thick = height * contour[3] * (1 - 0.45 * closure)
        band = np.minimum((0.68 - 0.32 * abs(slope)) * thick, 0.46 * (extent - edge))
        band = np.maximum(band, 0.025 * width)
        y = (
            edge
            + np.minimum(p * 14, 1) * band
            + np.maximum(0, (p * 14 - 1) / 13) * (extent - edge - band)
        )
    else:
        y = edge + p * (extent - edge)
    # Both edges share a closing margin outside the globe.
    r = np.hypot(x / width, y / width)
    if not stylized:
        z = -np.sqrt(np.maximum(0, (radius * 1.055) ** 2 - x * x - y * y))
        z -= 0.025 * width * (1 - p) ** 5
        z = np.minimum(z, -width * (radius / width - 0.09 - 0.29 * r * r))
        z += width * 0.45 * fb.ramp((r - 1.25) / 0.6)
    else:
        # A flatter anterior lid over the sphere reduces the normal change
        # when the upper margin moves down. Keep a skirt inside the cheek.
        z = -radius + width * (-0.058 + 0.198 * r * r)
        z -= width * 0.012 * (1 - p) ** 5
        z += width * (
            0.30 * fb.ramp((r - 1.54) / 0.36)
            + 0.84 * fb.ramp((abs(x / width) - 1.42) / 0.47)
        )
    if slope:
        outer = x / width * np.sign(slope)
        move = width * (
            0.36 * fb.ramp((outer - 0.53) / 1.1)
            + 3.55 * fb.ramp((outer - 1.14) / 0.51)
            + 0.30 * fb.ramp((abs(y / width) - 0.97) / 0.72)
            + 1.45 * fb.ramp((r - 1.21) / 0.64)
        )
        limit = -np.sqrt(np.maximum(0, (radius + 0.045 * width) ** 2 - x * x - y * y))
        z = np.minimum(
            z + abs(slope) * move,
            limit + width * 3.25 * fb.ramp((r - radius / width - 0.03) / 0.41),
        )
        # Wrap the outer tip back into the surface instead of extending
        # a flat strip past the socket in oblique views.
        x -= np.sign(slope) * abs(slope) * width * 0.18 * fb.ramp((outer - 1.1) / 0.8)
    if rim and not stylized:
        outer = x / width * np.sign(rim)
        # Recess the peripheral strip into the temple. The lid must
        # remain outside the globe throughout the blink.
        stop = -np.sqrt(np.maximum(0, (radius + 0.052 * width) ** 2 - x * x - y * y))
        depth = stop + width * 2.8 * fb.ramp((r - 1.7) / 0.18)
        z = np.minimum(
            z
            + width
            * abs(rim)
            * (0.39 * fb.ramp((outer - 0.55) / 1.0) + 3 * fb.ramp((r - 1.31) / 0.55)),
            depth,
        )
    xyz = np.stack([x, y, z], axis=-1)
    dx = np.gradient(xyz, axis=1)
    dy = np.gradient(xyz, axis=0)
    normals = np.cross(dy, dx) * (1 if upper else -1)
    normals /= np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-9)
    normals[np.linalg.norm(normals, axis=2) < 0.01] = [0, 0, -1]
    if face_normals is not None:
        coords = np.stack(
            (160 + x / width * pixels, 160 - y / width * pixels), axis=2
        ).astype("f")
        base = cv.remap(
            face_normals, coords, None, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE
        )
        if stylized:
            mix = 0.32 + 0.68 * fb.ramp((r - 0.55) / 0.65)
        else:
            mix = 0.1 + 0.90 * fb.ramp((np.hypot(x / width, y / height) - 0.65) / 0.82)
        if slope:
            # Tilt the rim towards the exposed temple. Use the unoccluded
            # cheek as a reference for the direction of falloff.
            blend = abs(slope) * fb.ramp((r - 0.4) / 0.87)
            axis = np.stack(
                [
                    0.44 * x / width + 0.29 * np.sign(slope),
                    0.18 * y / width,
                    np.full_like(x, -1),
                ],
                axis=2,
            )
            axis /= np.linalg.norm(axis, axis=2, keepdims=True)
            base = base * (1 - abs(slope)) + axis * abs(slope)
            mix += abs(slope) * (0.52 + 0.46 * blend - mix)
        normals += (base - normals) * mix[:, :, None]
        normals /= np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-8)
    color = np.broadcast_to(skin, xyz.shape).copy().astype(float)
    color *= 1 - 0.012 * np.exp(-p[:, :, None] * 4)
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

        if stylized:
            # Vertex colour stays fixed during glTF morphs. Keep the brow
            # shadow off the mobile centre of a tall lid.
            shade = fb.ramp((p - 0.10) / 0.5)[:, :, None]
            color = shade * color + (1 - shade) * np.asarray(skin)
    if slope:
        # Reuse the local tone where the lid meets the cheek.
        warm = np.asarray(skin, dtype=float)
        if surround is not None:
            lo = 160 + int(pixels * 1.08)
            hi = min(321, 160 + int(pixels * 1.47))
            if hi > lo:
                cheek = np.median(surround[lo:hi, 140:180], axis=(0, 1))
                # Estimate a skin gradient from the exposed cheek, excluding
                # dark lash and brow samples inside the old orbital region.
                f = fb.ramp((-y / width - 0.15) / 0.78)[:, :, None]
                warm = warm + (cheek - warm) * f
                warm *= 1 + 0.14 * f
        # Carry the temple colour across the outer strip.
        if surround is not None:
            iy = np.clip(np.rint(160 - y / width * pixels), 0, 320).astype(int)
            ix = int(np.clip(160 + np.sign(slope) * pixels * 1.4, 0, 320))
            edge = surround[iy, ix].astype(float)
            opacity = fb.ramp((x / width * np.sign(slope) - 0.56) / 0.84)[:, :, None]
            warm = warm + opacity * np.clip(edge - warm, -9, 12)
        color = (1 - abs(slope)) * color + abs(slope) * np.clip(warm, 0, 255)

    if upper and lash is not None:
        opacity = fb.ramp(contour[3] * height / (width * 0.11))
        if slope:
            opacity *= 1 - abs(slope) * fb.ramp((abs(x[0] / width) - 0.92) / 0.18)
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


def _lid_pair(eye, radius):
    width = eye["half_width"]
    h = eye["half_height"]
    stylized = eye["stylized"]
    surround = eye["surround"]
    face_normals = eye.pop("face_normals")
    contour, lash = eye.pop("contour"), eye.pop("lash")
    lids = []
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
                face_normals,
                temple_slope(eye),
                np.sign(eye["center"][0]) * eye.get("recess", 0),
            )
            for t in (0, 0.5, 1)
        ]
        shapes = stabilize_lids(shapes, eye, upper, contour)
        if eye.get("_field") is not None:
            shapes = socket_shading.shade_lids(shapes, eye, upper, eye["_field"])
        if upper:
            pos, normal, color, triangles = shapes[0]
            protected = socket_shading.protect_lid_tone(color, eye["skin"])
            eye["lid_tone_corrected"] = not np.array_equal(color, protected)
            shapes[0] = (pos, normal, protected, triangles)
        lids.append(shapes)
    return lids


def _sphere(eye):
    width = eye["half_width"]
    weight = abs(temple_slope(eye))
    radius = width * (1.53 - 0.35 * weight if eye["stylized"] else 1.64)
    center = np.asarray(eye["center"]) + [
        0,
        0,
        radius + width * (0.095 * weight - 0.025),
    ]
    return radius, center


def ease_sockets(vertices, triangles, eyes):
    from . import socket_depth

    for eye in eyes:
        radius, center = _sphere(eye)
        lids = _lid_pair(eye, radius)
        eye["_lids"] = lids
        if "_depth" in eye:
            eye["depth_eased"] = socket_depth.ease(
                vertices, triangles, eye, lids, radius, center
            )
        eye["inner_corner_eased"] = socket_depth.ease(
            vertices, triangles, eye, lids, radius, center, medial=True
        )
        if eye.get("static_lash_texels"):
            eye["wing_eased"] = socket_depth.ease_wing(vertices, triangles, eye)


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
    for eye, side in zip(eyes, ["L", "R"]):
        width = eye["half_width"]
        cap = max(eye["source_box"][2:]) * 0.5 / eye["source_half_width"]
        radius, center = _sphere(eye)
        ball = part(
            "Eye." + side,
            center,
            _globe(
                radius,
                min(cap * width, radius * 0.95),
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
        lids = eye.pop("_lids", None)
        if lids is None:
            lids = _lid_pair(eye, radius)
        for upper, shapes in zip((True, False), lids):
            node = part(
                ("UpperLid." if upper else "LowerLid.") + side,
                center,
                shapes[0],
                shapes[1:],
            )
            animate(
                node,
                "weights",
                frames,
                np.stack((values == 1, values == 2), axis=1).ravel(),
                "SCALAR",
            )
    for eye in eyes:
        eye.pop("_field", None)
        eye.pop("skin_fit", None)
        eye.pop("crease_map", None)
        eye.pop("surround", None)
    doc["buffers"][0]["byteLength"] = len(buf)


def temple_slope(eye):
    if not eye["stylized"]:
        return 0.0
    return float(np.sign(eye["center"][0]) * eye.get("recess", 0))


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
            width * (0.27 + 0.137 * r2)
            if eye["stylized"]
            else width * (0.16 + 0.085 * r2)
        )
        slope = temple_slope(eye)
        if slope:
            outer = x * np.sign(slope) / width
            slope = abs(slope)
            target += slope * width * (0.19 + 0.20 * fb.ramp(outer))
            # Keep the original brow and cheek. Recess the painted eye
            # behind the articulated lid, including the raised lash tips.
            blend = fb.ramp(
                (1.50 - np.hypot(x / width, y / (width * 0.85))) / 0.29
            ) * fb.ramp((2.0 - z / width) / 0.64)
            fade = (1 - slope) * fade + slope * blend

        if not eye["stylized"] and eye.get("recess", 0):
            outer = x / width * np.sign(center[0])
            back = fb.ramp((outer - 0.6) / 0.62) * fb.ramp((1.92 - outer) / 0.4)
            back *= fb.ramp((1.49 - abs(y / width)) / 0.54) * fb.ramp(
                (3.3 - z / width) / 1.4
            )
            fade = np.maximum(fade, 0.67 * eye["recess"] * back)
            target += width * 0.36 * eye["recess"] * back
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
