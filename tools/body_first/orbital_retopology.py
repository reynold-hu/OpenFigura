"""Build a connected, editable Blender preview from a source-mode fullbody run."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from openfigura._vendor import photo_paint as pp
from openfigura.backends import character_eyes as ce
from openfigura.backends import character_finish as cf
from openfigura.backends.fullbody import load, ramp, read


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(task, record):
    r = json.loads(record.read_text())
    if (
        r.get("status") != "needs_review"
        or r.get("finish", {}).get("eye_mode") != "source"
    ):
        raise ValueError("Expected a reviewed-by-audit source-mode candidate")
    src = (task / r["directory"]).resolve()
    if not src.is_relative_to(task.resolve()):
        raise ValueError("Source outside task")
    for name, key in [("base.glb", "baseline_sha256"), ("motion.glb", "motion_sha256")]:
        file = src / name
        if file.is_symlink() or digest(file) != r[key]:
            raise ValueError("Unverified " + name)
    return src, r


def get(src, r):
    doc, b = load(src / "motion.glb")
    b = bytearray(b)
    prim = doc["meshes"][0]["primitives"][0]
    xyz, uv, _norm, _w, f = cf.streams(doc, b, prim)
    d0, b0 = load(src / "base.glb")
    z0 = read(d0, b0, 0)
    origin = (z0.max(0) + z0.min(0)) * 0.5
    origin[1] = z0[:, 1].min()
    height = np.ptp(z0[:, 1])
    v = (xyz - origin) / height
    _, head = cf.matrices(d0, b0, origin, height)
    tex = ce.texture_rgb(
        {
            "materials": doc["materials"][:1],
            **{k: doc[k] for k in ("images", "textures", "bufferViews")},
        },
        b,
    )
    return doc, b, v, uv, f, r["finish"]["eyes"], height, origin, head, tex


def lid(doc, b, side, h, o, head, eye, upper, blink=1):
    node = next(
        m
        for m in doc["nodes"]
        if m.get("name") == ("UpperLid." if upper else "LowerLid.") + side
    )
    p = doc["meshes"][node["mesh"]]["primitives"][0]
    attrs = p["attributes"]
    a = read(doc, b, attrs["POSITION"])

    if blink is not None:
        a = a + read(doc, b, p["targets"][blink]["POSITION"])

    p3 = ((a + node["translation"] + head - o) / h - eye["center"]) / eye["half_width"]
    return p3[:97]


def edges(t):
    a = t.ravel()
    b = np.roll(t, -1, axis=1).ravel()
    return a, b


def conn(t):
    pts, tri = np.unique(t, return_inverse=True)
    a, b = edges(tri.reshape(-1, 3))
    _nc, labels = connected_components(
        coo_matrix((np.ones(len(a)), (a, b)), shape=(len(pts), len(pts))),
        directed=False,
    )
    return labels[tri.reshape(-1, 3)[:, 0]]


def cut(p, f, eye):
    wing = eye.get("joined_lash", False)
    ratio = eye["half_height"] / eye["half_width"]
    a = np.deg2rad(25 if wing else 20)
    X, Y, Z = p.T
    u = X * np.cos(a) + Z * np.sin(a)
    z = Z * np.cos(a) - X * np.sin(a)
    rad = np.hypot(
        u / np.where(u > 0, 2.62 if wing else 1.37, 1.63), Y / (0.99 + 0.69 * ratio)
    )
    rm = (rad < 1) & (z < 1.56) & (z > -1.75)
    removed = rm[f].any(1)
    if not removed.any() or removed.all():
        raise ValueError("Missing localized eye surface")
    s = conn(f[removed])
    c = p[f[removed]].mean(1)
    pick = s[np.argmin(np.linalg.norm(c, axis=1))]
    removed[removed] = s == pick
    s = conn(f[~removed])
    old = np.flatnonzero(~removed)
    near = np.unique(s[np.isin(f[~removed], np.unique(f[removed])).any(1)])
    removed[old] = np.isin(s, near[near != np.bincount(s).argmax()])
    t = f[removed]
    a, b = edges(t)
    key = np.minimum(a, b) * np.int64(len(p)) + np.maximum(a, b)
    _, idx, c = np.unique(key, return_index=True, return_counts=True)
    i = idx[c == 1]
    l = a[i]
    r = b[i]
    if (
        not len(l)
        or len(np.unique(l)) != len(l)
        or len(np.unique(t)) - len(c) + len(t) != 1
    ):
        raise ValueError("Cut is not a disk")
    return removed, l, r


def cycle(l, r):
    if len(l) < 3 or len(l) != len(r) or len(set(l)) != len(l) or set(l) != set(r):
        raise ValueError("Invalid orbital boundary")
    links = dict(zip(l, r, strict=True))
    order = [l[0]]
    for _ in range(len(l) - 1):
        order.append(links[order[-1]])
    if links[order[-1]] != order[0] or len(set(order)) != len(l):
        raise ValueError("Expected one orbital boundary")
    return order


def prepare(src, r, out):
    doc, b, v, uv, f, eyes, h, o, head, tex = get(src, r)
    w, ix, inv = np.unique(v, axis=0, return_index=True, return_inverse=True)
    fi = inv.ravel()[f]
    used = np.zeros(len(f), bool)
    for e, side in zip(eyes, "LR", strict=True):
        sign = np.sign(e["center"][0])
        width = e["half_width"]
        ratio = e["half_height"] / width
        if not sign or not width > 0 or not 0.18 < ratio < 1.32:
            raise ValueError("Unsupported source eye")
        plane = (w - e["center"]) / width
        plane[:, 0] *= sign
        rm, l, rim_end = cut(plane, fi, e)
        order = cycle(l, rim_end)
        # The face projects clockwise onto GLB XY.
        rim = plane[order].copy()
        rim[:, 0] *= sign
        rimc = pp.sample_rgb(tex, *(uv[ix[order]] * tex.shape[1::-1]).T)
        poses = np.array(
            [
                [lid(doc, b, side, h, o, head, e, u, t) for u in (True, False)]
                for t in [None, 0, 1]
            ]
        )
        gap = poses[0, 0, :, 1] - poses[0, 1, :, 1]
        active = np.flatnonzero(gap > max(0.025, 0.045 * gap.max()))
        if len(active) < 12:
            raise ValueError("Missing aperture")
        lo, hi = active[0], active[-1]
        poses = poses[:, :, lo : hi + 1].copy()
        poses[:, :, [0, -1]] = poses[:, :, [0, -1]].mean(1, keepdims=True)
        poses[2] = poses[2].mean(0, keepdims=True)
        # Smooth the endpoints to avoid folding near the corners.
        poses[:, :, :, 1:] = gaussian_filter1d(
            poses[:, :, :, 1:], 1.6, axis=2, mode="nearest"
        )
        poses[:, :, [0, -1]] = poses[:, :, [0, -1]].mean(1, keepdims=True)
        poses[2, :, :, 1] += (
            0.102 * gap.max() * np.sin(np.linspace(0, np.pi, hi - lo + 1))
        )
        poses[1, :, :, 1] = (poses[2, :, :, 1] + poses[0, :, :, 1]) * 0.5
        m = hi - lo
        count = m * 2
        edge = np.concatenate((poses[:, 0], poses[:, 1, -2:0:-1]), axis=1)
        t = np.linspace(0, 2 * np.pi, count, endpoint=False)
        # Taper motion near the two canthi.

        # Upper strip runs left to right, lower strip returns.
        extent = 1.50 if e.get("joined_lash") else 1.17
        ex = -np.cos(t) * extent
        ey = (
            np.sin(t) * (0.84 + 1.04 * ratio if e.get("joined_lash") else 0.85 + ratio)
            + np.cos(t) * 0.5 * (edge[0, 0, 1] - edge[0, m, 1])
            + 0.5 * (edge[0, 0, 1] + edge[0, m, 1]) * np.cos(t) ** 2
        )
        anchor = np.stack((ex, ey), axis=1)

        # Smooth rim over arc length in a temple-aligned chart
        ang = np.deg2rad(25 if e.get("joined_lash") else 20)
        chart = np.c_[
            rim[:, 0] * np.cos(ang) + sign * rim[:, 2] * np.sin(ang), rim[:, 1]
        ]
        ang0 = np.arctan2(chart[:, 1], -chart[:, 0])
        step = np.angle(np.exp(1j * (np.roll(ang0, -1) - ang0)))

        if step.sum() < 0:
            raise ValueError("winding")
        phase = (
            np.r_[0.0, np.cumsum(np.maximum(0.012, step[:-1]))]
            * 2
            * np.pi
            / np.maximum(0.012, step).sum()
            + ang0[0]
        )
        phase += np.angle(np.mean(np.exp(1j * (ang0 - phase))))
        # Stitch in phase order to avoid chords crossing the intact face.
        start = np.argmin(abs(np.angle(np.exp(1j * phase))))
        seq = np.roll(np.arange(len(rim)), -start)
        phase2 = np.unwrap(phase[seq])
        phase2 -= 2 * np.pi * round(phase2[0] / (2 * np.pi))
        stitch = []
        i = j = 0
        while i < len(seq) or j < count:
            a = seq[i % len(seq)]
            d = len(seq) + j % count
            if i < len(seq) and (
                j == count
                or (phase2[i + 1] if i + 1 < len(seq) else phase2[0] + 2 * np.pi)
                < 2 * np.pi * (j + 1) / count
            ):
                i += 1
                stitch.append([a, seq[i % len(seq)], d])
            else:
                j += 1
                stitch.append([a, len(seq) + j % count, d])
        stitch = np.array(stitch)

        def interp(arr, s=1.6, t=t, phase=phase):
            data = gaussian_filter1d(arr, s, axis=0, mode="wrap")
            return np.stack(
                [np.interp(t, phase, row, period=2 * np.pi) for row in data.T], axis=1
            )

        target = interp(rim)
        ease = 0.15
        anchor = (1 - ease) * anchor + ease * target[:, :2] * 0.85
        if e.get("joined_lash"):
            anchor[:, 1] -= 0.14 * ramp((anchor[:, 1] - 0.9) / 0.72)
            anchor[:, 1] -= (
                0.24
                * ramp((anchor[:, 0] * sign - 0.61) / 0.64)
                * ramp((anchor[:, 1] - 0.38) / 0.64)
            )
            anchor[:, 0] -= (
                sign
                * 0.12
                * ramp((anchor[:, 0] * sign - 0.68) / 0.6)
                * ramp((anchor[:, 1] - 0.52) / 0.6)
            )
        # Preserve brow and cheek skin. Mix only away from the eyelash.
        tone = interp(rimc, 1.2)
        skin = np.array(e["skin"])
        node = next(m for m in doc["nodes"] if m.get("name") == "UpperLid." + side)
        p = doc["meshes"][node["mesh"]]["primitives"][0]
        lash = read(doc, b, p["attributes"]["COLOR_0"])[lo : hi + 1]
        layers = 13 if e.get("joined_lash") else 11
        radius, ball = ce._sphere(e)
        radius /= width
        cz = (ball[2] - e["center"][2]) / width
        if e.get("joined_lash"):
            target[:, 2] = np.minimum(target[:, 2], 0.94)
            anchor[:, 0] = np.clip(anchor[:, 0], -1.46, 1.46)
        if not e.get("joined_lash"):
            radius *= 0.79
            cz -= 0.21 * 1.64

        # limit pigmentation from brow and hair
        tone = np.clip(tone, skin - 19, skin + 20)
        if not e.get("joined_lash"):
            # Carry local lower-lid variation into the static transition.
            tone = np.clip(interp(rimc, 0.85), skin - 42, skin + 28)
        pos = []
        color = []
        faces = []
        # Preserve the aperture at the corners, tapering the wedge.
        if e.get("joined_lash"):
            edge[:, :, 1] = gaussian_filter1d(edge[:, :, 1], 1.9, axis=1, mode="wrap")
            radius *= 0.95
            cz -= 0.05 * 1.53
        strength = ramp((abs(np.cos(t)) - 0.84) / 0.16)
        edge[:, :, 1] += (edge[2, :, 1] - edge[:, :, 1]) * strength * 0.8
        corner = np.where(np.cos(t) > 0, edge[2, 0, 1], edge[2, m, 1])
        edge[:, :, 1] += (corner - edge[:, :, 1]) * strength**6 * 0.45
        anchor[:, 1] += strength * (
            corner - np.where(np.cos(t) > 0, anchor[0, 1], anchor[m, 1])
        )
        # Do not let an irregular endpoint tilt the strip through itself.
        edge[:, :, [2]] = gaussian_filter1d(edge[:, :, [2]], 2.5, axis=1, mode="wrap")
        for i in range(layers + 1):
            a = i / layers
            xy = edge[:, :, :2] * (1 - a) + a * anchor

            z = (
                edge[:, :, 2] * (1 - a)
                + a * target[:, 2] * 0.68
                - 0.12 * np.sin(a * np.pi)
            )
            z -= 0.048 * a
            if e.get("joined_lash"):
                z -= 0.17 * a * ramp((xy[:, :, 1] - 0.72) / 0.45)
            rr = (xy * xy).sum(2)
            stop = cz - np.sqrt(np.maximum((radius + 0.048) ** 2 - rr, 0))
            z = np.minimum(z, stop)
            z = gaussian_filter1d(z, 1.05, axis=1, mode="wrap")
            if i == 0:
                z[2, m + 1 :] = z[2, m - 1 : 0 : -1]
            z = np.minimum(z, stop)
            pos.append(np.dstack((xy, z)))
            col = (skin + (tone - skin) * ramp((a - 0.15) / 0.85)) / 255.0
            col = col**2.2
            if i < 3:
                col[: m + 1] += ([1.0, 0.82, 0.08][i]) * (lash - col[: m + 1])
            color.append(col)
            if i:
                for j in range(count):
                    b0 = (i - 1) * count + j
                    b1 = (i - 1) * count + (j + 1) % count
                    faces.extend([[b0, b0 + count, b1 + count], [b0, b1 + count, b1]])
        faces = np.array(faces)
        ids = np.r_[
            np.arange(len(rim)) + (layers + 1) * count,
            np.arange(count) + layers * count,
        ]
        faces = np.vstack([faces, ids[stitch]])
        pts = np.concatenate(pos, axis=1)
        col = np.vstack(color + [np.clip(rimc / 255, 0, 1) ** 2.2])
        pts[2, m + 1 : 2 * m] = pts[2, m - 1 : 0 : -1]
        # choose diagonals that retain orientation across both targets
        for j in range(0, 2 * layers * count, 2):
            corners = faces[j : j + 2]
            a0, b0, c0 = corners[0]
            d0 = corners[1, 2]
            alt = np.array([[a0, b0, d0], [b0, c0, d0]])

            def score(tt, pts=pts):
                aa, bb, cc = pts[:, tt].transpose(2, 0, 1, 3)
                ns = np.cross(bb - aa, cc - aa)
                return ((ns * ns[0]).sum(2) / (ns[0] * ns[0]).sum(1)).min()

            if score(corners) < 0.22 and score(alt) > score(corners):
                faces[j : j + 2] = alt
        points = (pts * width + e["center"]) * h + o
        # Cut the buried sheet separately. Keep the outer scan shell.
        q = fi[~rm]
        inside = np.linalg.norm(plane - [0, 0, cz], axis=1) < radius + (
            0.49 if e.get("joined_lash") else 0.29
        )
        tri = q[inside[q].any(1)]
        labels = conn(tri)
        contact = np.unique(labels[np.isin(tri, order).any(1)])
        hidden = np.unique(tri[~np.isin(labels, contact)])
        internal = np.isin(fi, hidden).any(1)
        if not internal.any():
            raise ValueError("No separate orbital interior")

        def border(mask):
            a, b = edges(fi[mask])
            key = np.minimum(a, b) * np.int64(len(w)) + np.maximum(a, b)
            _, idx, c = np.unique(key, return_index=True, return_counts=True)
            i = idx[c == 1]
            return a[i], b[i]

        # An internal island wholly cut off by the new cavity has no connection to the rig.
        keep = np.flatnonzero(~internal)
        groups = conn(fi[keep])
        adjacent = np.unique(groups[np.isin(fi[keep], np.unique(fi[internal])).any(1)])
        internal[keep] = np.isin(
            groups, adjacent[adjacent != np.bincount(groups).argmax()]
        )
        for _ in range(8):
            start, end = border(internal)
            ids, c = np.unique(start, return_counts=True)
            if not len(c):
                raise ValueError("No cavity boundary")
            if c.max() == 1:
                break
            internal |= np.isin(fi, ids[c > 1]).any(1)
        if (
            c.max() != 1
            or set(start) != set(end)
            or np.any(rm & internal)
            or np.any(used & (rm | internal))
        ):
            raise ValueError("Ambiguous internal boundary")
        used |= rm | internal
        if (np.abs(plane[np.unique(fi[rm | internal])]) > [4, 4, 5]).any():
            raise ValueError("Cut extends outside orbit")
        choose = np.flatnonzero(np.isin(inv, start))
        band = np.array(order)
        for _ in range(5):
            band = np.unique(fi[np.isin(fi, band).any(1)])
        centre = ball * h + o
        np.savez(
            out / (side + ".npz"),
            centre=centre[[0, 2, 1]] * [1, -1, 1],
            width=width * h,
            hidden=choose,
            inside=ix[np.c_[start, end]],
            remove=np.flatnonzero(rm | internal),
            rim=ix[order],
            scale=radius / (ce._sphere(e)[0] / width),
            co=points[:, :, [0, 2, 1]] * [1, -1, 1],
            faces=faces,
            colors=col,
            m=m,
            merge=np.flatnonzero(np.isin(inv, band)),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    src, r = inputs(args.task, args.record)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    prepare(src, r, out)
    if digest(src / "motion.glb") != r["motion_sha256"]:
        raise ValueError("Motion changed")
    worker = Path(__file__).with_name("orbital_blender.py")
    with (out / "build.log").open("x") as log:
        subprocess.run(
            [
                "blender",
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "5",
                "--python-exit-code",
                "1",
                "-P",
                str(worker),
                "--",
                str(src / "motion.glb"),
                str(out),
            ],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    (out / "manifest.json").write_text(
        json.dumps(
            {
                "source": r["motion_sha256"],
                "blend": digest(out / "motion.blend"),
                "visual_approval": "pending",
                "status": "experimental",
                "worker": digest(worker),
                "prepare": digest(Path(__file__)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
