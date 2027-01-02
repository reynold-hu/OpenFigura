"""Read or write the local orbital shape keys in a fresh Blender process."""

import json
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np

src = Path(bpy.data.filepath).parent
stage = sys.argv[-2].removesuffix("-face")
transition = sys.argv[-2].endswith("-face")
out = Path(sys.argv[-1])


def extract():
    (obj,) = [
        o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature()
    ]
    mesh = obj.data
    tri = np.empty((len(mesh.polygons), 3), "i")
    mesh.loops.foreach_get("vertex_index", tri.ravel())
    mat = np.empty(len(tri), "i")
    mesh.polygons.foreach_get("material_index", mat)
    if list(mesh.shape_keys.key_blocks.keys()) != ["Basis", "HalfBlink", "Blink"]:
        raise ValueError("Unexpected shape keys")
    poses = np.empty((3, len(mesh.vertices), 3), "f")
    for key, p in zip(mesh.shape_keys.key_blocks, poses, strict=True):
        key.data.foreach_get("co", p.ravel())
    if transition:
        np.save(out / "basis.npy", poses[0])
    for side in "LR":
        a = json.loads((src / (side + ".json")).read_text())
        cfg = np.load(src / (side + ".npz"))
        ids = np.array(a["indices"] + a["outer"])
        rings = [len(a["indices"]), len(ids)]
        for lvl in range(5):
            more = np.setdiff1d(tri[np.isin(tri, ids).any(1) & (mat == 0)], ids)
            ids = np.r_[ids, more]
            rings.append(len(ids))
        if ids.min() < 0 or ids.max() >= len(mesh.vertices):
            raise ValueError("Invalid vertex index")
        lookup = np.full(len(poses[0]), -1)
        lookup[ids] = np.arange(len(ids))
        faces = lookup[tri[np.isin(tri, ids).all(1)]]
        group = obj.vertex_groups["Patch." + side].index
        if not np.array_equal(
            np.sort(a["indices"]),
            np.array(
                sorted(
                    v.index
                    for v in mesh.vertices
                    if any(g.group == group for g in v.groups)
                )
            ),
        ):
            raise ValueError("Patch membership differs from scene")
        if (
            len(np.unique(ids)) != len(ids)
            or not np.isfinite(cfg["width"])
            or cfg["width"] <= 0
        ):
            raise ValueError("Invalid local coordinates")
        if len(a["indices"]) != cfg["co"].shape[1] or not np.allclose(
            poses[0, ids[: rings[0]]], cfg["co"][0], atol=1e-6
        ):
            raise ValueError("Source and patch mismatch")
        points = (poses[:, ids] - cfg["centre"]) / cfg["width"]
        print(side, rings, points.shape, faces.shape, flush=True)
        np.savez(
            out / (side + "-input.npz"),
            points=points,
            ids=ids,
            rings=rings,
            faces=faces,
            center=cfg["centre"],
            width=cfg["width"],
            radius=cfg["radius"] / cfg["width"],
            m=a["m"],
        )


def apply():
    (body,) = [
        o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature()
    ]
    m = body.data
    idx = np.empty(len(m.loops), "i")
    m.loops.foreach_get("vertex_index", idx)
    custom = np.empty((len(idx), 3), "f")
    m.corner_normals.foreach_get("vector", custom.ravel())
    if transition:
        basis = np.load(out / "basis.npy")
        combined = basis.copy()
    for s in "LR":
        a = np.load(out / (s + "-candidate.npz"))
        shutil.copyfile(src / (s + ".json"), out / (s + ".json"))
        lid = json.loads((src / (s + ".json")).read_text())["indices"]
        ids = a["ids"]
        if (
            not np.array_equal(ids[: len(lid)], lid)
            or len(np.unique(ids)) != len(ids)
            or ids.max() >= len(m.vertices)
            or ids.min() < 0
        ):
            raise ValueError("Vertex order mismatch")
        pts = a["points"].copy()
        if transition:
            pts += combined[ids] - basis[ids]
            combined[ids] = pts[0]
        elif len(ids) != len(lid):
            raise ValueError("Unexpected additional vertices")
        for key, p in zip(m.shape_keys.key_blocks, pts, strict=True):
            for i, v in zip(a["ids"], p, strict=True):
                key.data[int(i)].co = v
        for i, v in zip(a["ids"], pts[0], strict=True):
            m.vertices[int(i)].co = v
    m.update()
    # Geometry normal shift across closing
    f = idx.reshape(-1, 3)
    for s in "LR":
        a = np.load(out / (s + "-candidate.npz"))
        ids = np.array(json.loads((src / (s + ".json")).read_text())["indices"])
        tri = f[np.isin(f, ids).any(1)]
        sel = np.isin(idx, ids)
        normals = []
        for key in [m.shape_keys.key_blocks["Basis"], m.shape_keys.key_blocks["Blink"]]:
            p = np.empty((len(m.vertices), 3), "f")
            key.data.foreach_get("co", p.ravel())
            h = p[tri]
            area = np.cross(h[:, 1] - h[:, 0], h[:, 2] - h[:, 0])
            vec = np.zeros_like(p)
            for j in range(3):
                np.add.at(vec, tri[:, j], area)
            val = vec[idx[sel]]
            normals.append(
                val / np.maximum(1e-8, np.linalg.norm(val, axis=1, keepdims=True))
            )
        # counter half the normal change to keep highlights similar
        v = custom[sel] + 0.48 * (normals[0] - normals[1])
        custom[sel] = v / np.maximum(1e-8, np.linalg.norm(v, axis=1, keepdims=True))
    if transition:
        transition_shading(m, idx, custom)
    m.normals_split_custom_set(custom)
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "motion.blend"), copy=True)


def transition_shading(m, idx, custom):
    # Fair the normal field in an overlap band, keeping the lash margin separate.
    pos = np.empty((len(m.vertices), 3), "f")
    m.vertices.foreach_get("co", pos.ravel())
    info = out
    for s in "LR":
        config = np.load(info / (s + "-input.npz"))
        ids = config["ids"]
        rings = config["rings"]
        n = int(rings[0])
        count = int(config["m"]) * 2
        tri = config["faces"]
        a, b = tri.ravel(), np.roll(tri, 1, axis=1).ravel()
        p = config["points"][0]
        sel = np.isin(idx, ids)
        lookup = np.full(len(pos), -1)
        lookup[ids] = np.arange(len(ids))
        sub = lookup[idx[sel]]

        def normalize(q):
            return q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)

        nor = np.zeros_like(p)
        np.add.at(nor, sub, custom[sel])
        nor = normalize(nor)
        original = nor.copy()
        h = pos[ids][tri]
        area = np.cross(h[:, 1] - h[:, 0], h[:, 2] - h[:, 0])
        geo = np.zeros_like(p)
        for j in range(3):
            np.add.at(geo, tri[:, j], area)
        geo = normalize(geo)

        # Fit a single face profile over both sides of the orbital rim.
        tall = np.ptp(p[:count, 2]) > np.ptp(p[:count, 0])
        outer = p[:, 0] * np.sign(config["center"][0])
        t = np.clip((outer + 0.4) / 2, 0, 1)
        guide = normalize(
            np.stack(
                [
                    np.sign(config["center"][0]) * (0.16 + 0.37 * t),
                    np.ones(len(p)),
                    0.13 * p[:, 2],
                ],
                1,
            )
        )
        alpha = np.interp(
            np.arange(len(p)),
            [0, n * 0.6, n, rings[1], rings[4], rings[5]],
            [0.34, 0.75, 0.9, 0.9, 0.2, 0],
        )
        nor = normalize(
            (1 - alpha[:, None]) * nor + alpha[:, None] * (0.5 * guide + 0.5 * geo)
        )
        weights = np.exp(-np.sum((p[a] - p[b]) ** 2, axis=1) / 0.12) * np.clip(
            (np.sum(nor[a] * nor[b], axis=1) - 0.24) / 0.55, 0, 1
        )
        den = np.bincount(a, weights, minlength=len(p)).clip(0.1)
        weight = np.interp(
            np.arange(len(p)),
            [0, count, n, rings[1], rings[3], rings[5]],
            [0.25, 0.4, 1, 1, 0.66, 0],
        )
        for _ in range(23):
            avg = np.stack(
                [np.bincount(a, weights * v[b], minlength=len(p)) / den for v in nor.T],
                axis=1,
            )
            nor = normalize(nor + (avg - nor) * 0.65 * weight[:, None])
        factor = 0.08 if tall else 0.8
        custom[sel] = normalize(custom[sel] + factor * (nor - original)[sub])
        detail = np.load(out / (s + "-detail.npz"))
        ink = 0.52 * detail["ink"]
        if not tall:
            face_layer = m.color_attributes.get("Color")
            if face_layer:
                attr = face_layer.data
                values = np.empty((len(idx), 4), "f")
                attr.foreach_get("color", values.ravel())
                mask = (sub >= n) & (sub < rings[4])
                at = np.flatnonzero(sel)[mask]
                fade = np.interp(sub[mask], [n, rings[1], rings[4]], [1, 1, 0])
                values[at, :3] *= 1 + np.minimum(ink[sub[mask]] * fade, 0)[:, None]
                attr.foreach_set("color", values.ravel())
            attr = m.color_attributes["Orbit"].data
            values = np.empty((len(idx), 4), "f")
            attr.foreach_get("color", values.ravel())
            where = sub < rings[1]
            at = np.flatnonzero(sel)[where]
            weight = np.interp(sub[where], [0, count, 3 * count, n], [0, 0, 1, 1])
            values[at, :3] *= 1 + (ink[sub[where]] * weight)[:, None]
            attr.foreach_set("color", values.ravel())
        if tall:
            # Reduce excessive shadow contrast where normals point inward.
            alpha = np.interp(
                np.arange(len(p)),
                [0, n * 0.5, n, rings[1], rings[4]],
                [0.02, 0.09, 0.10, 0.075, 0],
            )
            custom[sel] = normalize(
                custom[sel] + (alpha[:, None] * (guide - original))[sub]
            )
            # Extend the existing lash from measured outer corner along the lid rows.
            paint = m.color_attributes["Orbit"].data
            colors = np.empty((len(idx), 4), "f")
            paint.foreach_get("color", colors.ravel())
            tone = colors[sel, :3]
            line = (sub < count // 2) & (sub > 0)
            pigment = np.median(tone[line], axis=0)
            extension = detail["lash"]
            area = np.zeros(len(ids))
            area[:n] = extension * 0.91
            tone += area[sub, None] * np.minimum(0, pigment - tone)
            colors[sel, :3] = tone
            paint.foreach_set("color", colors.ravel())


if stage == "extract":
    extract()
elif stage == "apply":
    apply()
else:
    raise ValueError("Unknown stage")
