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


def locate(doc, blob, points, faces, uv, neck):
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
    aspect = np.mean([h / w for _, w, h in pair])
    spacing = pair[1][0][0] - pair[0][0][0]
    stylized = aspect > 1.15
    width = spacing * (0.179 if stylized else 0.198)
    height = width * (1.046 if stylized else 0.345)
    if max(abs(c[0] - 512) for c, _, _ in pair) > spacing * 0.75:
        raise ValueError("Face is not frontal")
    eyes = []
    for c, w, h in pair:
        x, y = np.rint(c).astype(int)
        z = np.median(depth[y - 8 : y + 9, x - 8 : x + 9])
        if not np.isfinite(z):
            raise ValueError("Missing eye depth")
        skin = rgb[y + int(height * 1.8) : y + int(height * 2.6), x - 20 : x + 20]
        eyes.append(
            {
                "center": [(c[0] - 512) / scale, 1 - c[1] / scale, float(z)],
                "skin": np.median(skin.reshape(-1, 3), 0).tolist(),
                "half_width": width / scale,
                "half_height": height / scale,
                "stylized": bool(stylized),
            }
        )
    if not stylized:
        mean = np.mean([item["skin"] for item in eyes], axis=0).tolist()
        for eye in eyes:
            eye["skin"] = mean
    for eye in eyes:
        cx, cy, _ = eye["center"]
        x = int(512 + cx * scale)
        y = int((1 - cy) * scale)
        # Preserve local complexion variation outside the moving margin.
        patch = rgb[y - 160 : y + 161, x - 160 : x + 161].copy()
        if patch.shape != (321, 321, 3):
            raise ValueError("Insufficient visible skin around the eye")
        sy, sx = np.indices((321, 321)) - 160
        inside = (sx / (width * 1.26)) ** 2 + (sy / (height * 1.24)) ** 2 < 1
        mask = (inside | (patch.mean(2) < 112)).astype("u1")
        patch = cv.inpaint(patch, mask, 5, cv.INPAINT_TELEA)
        eye["surround"] = cv.GaussianBlur(patch, (19, 19), 4)
        eye["pixels"] = width
    return eyes


def _linear(color):
    return (np.asarray(color) / 255.0) ** 2.2


def _globe(radius, iris, stylized):
    # Angular samples around the optical axis. The cornea and iris move
    # together as a rigid child of the head. No screen-space gaze warp.
    samples = [
        (0.001, [23, 14, 12]),
        (0.42, [24, 14, 12]),
        (0.46, [50, 28, 18]),
        (0.80, [87, 51, 29]),
        (0.93, [57, 32, 23]),
        (0.98, [38, 21, 16]),
        (1.025, [232, 219, 208]),
        (1.1, [239, 226, 214]),
    ]
    a = np.arcsin(iris / radius)
    rings = np.r_[
        np.linspace(0.003, a * 1.1, 34), np.linspace(a * 1.1 + 0.02, np.pi - 0.025, 56)
    ]
    phi = np.arange(80) * 2 * np.pi / 80
    x = np.sin(rings[:, None]) * np.cos(phi)
    y = np.sin(rings[:, None]) * np.sin(phi)
    z = -np.cos(rings[:, None]) + 0 * x
    n = np.stack((x, y, z), axis=-1).reshape(-1, 3)
    n = np.vstack((n, [0, 0, -1], [0, 0, 1]))
    factor = np.arccos(-n[:, 2]) / a
    values = np.array([col for _, col in samples])
    if stylized:
        values[2:5] = [[62, 39, 26], [91, 59, 42], [58, 36, 26]]
    color = np.stack(
        [np.interp(factor, [s for s, _ in samples], channel) for channel in values.T], 1
    )
    for u, v, r in [(-0.34, 0.43, 0.156), (0.32, -0.34, 0.055)]:
        catch = (
            (n[:, 0] * radius / iris - u) ** 2 + (n[:, 1] * radius / iris - v) ** 2
            < r * r
        ) & (n[:, 2] < 0)
        color[catch] = [255, 249, 237]
    tri = []
    for i in range(len(rings)):
        for j in range(80):
            k = i * 80 + j
            l = i * 80 + (j + 1) % 80
            if i:
                tri.extend(((k - 80, l - 80, k), (l - 80, l, k)))
            else:
                tri.append((len(n) - 2, l, k))
            if i == len(rings) - 1:
                tri.append((k, l, len(n) - 1))
    return radius * n, n, _linear(color), tri


def _lid(
    radius, width, height, skin, upper, stylized, closure, surround=None, pixels=None
):
    """Latitudinal strips fitted to the globe, with a shared closing margin."""
    u, p = np.meshgrid(np.linspace(-1, 1, 65), np.linspace(0, 1, 23))
    x = u * width * 1.9
    envelope = np.maximum(0, 1 - (x / width) ** 2) ** (0.52 if stylized else 0.96)
    seam = -0.27 * height * envelope
    margin = (1 if upper else -0.84) * height * envelope
    y = (1 - p) * (margin * (1 - closure) + seam * closure) + p * (
        1 if upper else -1
    ) * width * 1.9
    # Both eyelid edges follow the same sphere even when the lid is closed.
    z = -np.sqrt(np.maximum(0, (radius * 1.055) ** 2 - x * x - y * y))
    z -= 0.025 * width * (1 - p) ** 5
    # Soft peripheral rim burying the old paint without a vertical cliff.
    r = np.hypot(x / width, y / width)
    z = np.minimum(z, -width * (radius / width - 0.09 - 0.29 * r * r))
    if not stylized:
        z += width * 0.45 * fb.ramp((r - 1.25) / 0.6)
    else:
        z += width * 0.15 * fb.ramp((r - 1.25) / 0.56)
    xyz = np.stack([x, y, z], axis=-1)
    dx = np.gradient(xyz, axis=1)
    dy = np.gradient(xyz, axis=0)
    normals = np.cross(dy, dx) * (1 if upper else -1)
    normals /= np.maximum(np.linalg.norm(normals, axis=2, keepdims=True), 1e-9)
    normals[np.linalg.norm(normals, axis=2) < 0.01] = [0, 0, -1]
    color = np.broadcast_to(skin, xyz.shape).copy().astype(float)
    color *= 1 - 0.06 * np.exp(-p[:, :, None] * 4)
    if not stylized:
        color *= 1 - 0.13 * np.exp(-p[:, :, None] * 5)
    if surround is not None:
        coords = np.stack((160 + x / width * pixels, 160 - y / width * pixels), axis=2)
        sampled = cv.remap(
            surround,
            coords.astype("f"),
            None,
            cv.INTER_LINEAR,
            borderMode=cv.BORDER_REPLICATE,
        )
        blend = fb.ramp((np.hypot(x / width, y / height) - 0.72) / 0.53)[:, :, None]
        color = color * (1 - blend) + sampled * blend
    if upper:
        color[0 : 2 if stylized else 1, abs(x[0]) < width * 0.99] = [42, 24, 18]
        if not stylized:
            color[1, abs(x[0]) < width * 0.98] = [119, 66, 50]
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
    for name, rough in [("Cornea", 0.28), ("Eyelids", 0.74)]:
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
        radius = width * (1.92 if stylized else 1.64)
        center = np.asarray(eye["center"]) + [0, 0, radius - width * 0.025]
        ball = part(
            "Eye." + side,
            center,
            _globe(radius, width * (0.926 if stylized else 0.517), stylized),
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
            width * (0.24 + 0.13 * r2)
            if eye["stylized"]
            else width * (0.16 + 0.085 * r2)
        )
        # Keep part of the measured depth to avoid flattening multiple skin layers.
        v[:, 2] += 0.92 * fade * (target - z)
