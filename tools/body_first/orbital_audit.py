"""Inspect the evaluated connected eye surfaces and surrounding skin in Blender."""

import json
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def tree(p, t):
    return BVHTree.FromPolygons(p.tolist(), t.tolist(), all_triangles=True)


def overlaps(first, second, ta, tb, same=False):
    return sum(
        not set(ta[i]).intersection(tb[j])
        for i, j in first.overlap(second)
        if not same or i < j
    )


def inspect(scene, obj, out, side):
    rec = json.loads((out / (side + ".json")).read_text())
    other = json.loads((out / (("R" if side == "L" else "L") + ".json")).read_text())
    idx = np.asarray(rec["indices"] + rec["outer"])
    m = rec["m"]
    mesh = obj.data
    tri = np.empty((len(mesh.polygons), 3), "i")
    mesh.loops.foreach_get("vertex_index", tri.ravel())
    material = np.empty(len(tri), "i")
    mesh.polygons.foreach_get("material_index", material)
    eye = scene.objects["Eye." + side]
    deps = bpy.context.evaluated_depsgraph_get()
    vertices = np.empty((len(mesh.vertices), 3), "f")
    globe_faces = [f.vertices[:] for f in eye.data.polygons]
    frames = []
    for frame in range(121):
        scene.frame_set(frame)
        obj.evaluated_get(deps).data.vertices.foreach_get("co", vertices.ravel())
        matrix = obj.matrix_world.inverted() @ eye.matrix_world
        ball = BVHTree.FromPolygons(
            [matrix @ v.co for v in eye.data.vertices], globe_faces, all_triangles=True
        )
        p = vertices[idx]
        if frame == 0:
            radius = max(v.co.length for v in eye.data.vertices) * matrix.to_scale()[0]
            near = np.linalg.norm(vertices - matrix.translation, axis=1) < radius * 2.3
            mask = np.isin(tri, rec["indices"]).any(1)
            patch = tri[mask]
            lookup = np.full(len(vertices), -1, int)
            lookup[idx] = np.arange(len(idx))
            local = lookup[patch]
            if local.min() < 0:
                raise ValueError("Unexpected patch indexing")
            loop = rec["outer"]
            edges = np.sort(np.stack([tri, np.roll(tri, -1, axis=1)], axis=-1), axis=-1)
            targets = {
                tuple(sorted((a, b)))
                for a, b in zip(loop, loop[1:] + loop[:1], strict=True)
            }
            for region in [mask, ~mask]:
                hits = edges[region].reshape(-1, 2)
                hits = hits[np.isin(hits, loop).all(1)]
                common = [tuple(e) for e in hits if tuple(e) in targets]
                if len(common) != len(targets) or set(common) != targets:
                    raise ValueError(
                        "Lid and scan do not share the complete cut boundary"
                    )
            around = near[tri].any(1) & ~mask
            groups = [tri[around & (material == i)] for i in [0, 1]]
            maps = [np.unique(t, return_inverse=True) for t in groups]
        lid = tree(p, local)
        base, cap = [tree(vertices[ids], faces.reshape(-1, 3)) for ids, faces in maps]
        a, b, c = p[local].transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        length = np.linalg.norm(p[local] - p[np.roll(local, 1, 1)], axis=2)
        if frame == 0:
            reference = normal
            rest = length
        gap = np.linalg.norm(
            p[1:m] - p[2 * m - 1 : m : -1], axis=1
        ).max() / np.linalg.norm(p[0] - p[m])
        closed = any(start <= frame <= start + 2 for start in (23, 63, 98))
        # At full closure pairs of rim vertices are in intentional contact.
        contact = local.copy()
        if closed:
            lower = (contact > m) & (contact < 2 * m)
            contact[lower] = 2 * m - contact[lower]
        # A nearby opposite lid can enter the cavity BVH on narrow faces.
        # Preserve all pairs. Report exact opposite-lid closure contacts
        # separately, using the same margin correspondence as the near lid.
        wall = groups[1]
        opposite_contact = 0
        if closed:
            count = other["m"]
            ids = other["indices"]
            lookup_other = np.arange(len(vertices))
            lookup_other[ids[count + 1 : 2 * count]] = ids[count - 1 : 0 : -1]
            wall = lookup_other[wall]
            opposite_contact = overlaps(
                cap, cap, groups[1], groups[1], True
            ) - overlaps(cap, cap, wall, wall, True)
        frames.append(
            {
                "frame": frame,
                "closed": closed,
                "gap": float(gap),
                "flips": int(((reference * normal).sum(1) <= 0).sum()),
                "stretch": float((length / rest).max()),
                "lid_globe": len(lid.overlap(ball)),
                "lid_skin": overlaps(lid, base, patch, groups[0]),
                "lid_cap": overlaps(lid, cap, patch, groups[1]),
                "lid_self": overlaps(lid, lid, contact, contact, True),
                "cap_skin": overlaps(cap, base, groups[1], groups[0]),
                "cap_self": overlaps(cap, cap, wall, wall, True),
                "opposite_margin_contacts": opposite_contact,
                "cap_globe": len(cap.overlap(ball)),
                "skin_globe": len(base.overlap(ball)),
                "scan_self": overlaps(base, base, groups[0], groups[0], True),
            }
        )
    peaks = {
        k: max(row[k] for row in frames)
        for k in frames[0]
        if k not in ["frame", "closed", "gap", "opposite_margin_contacts"]
    }
    peaks["closed_gap"] = max(row["gap"] for row in frames if row["closed"])
    print(side, peaks, flush=True)
    return {
        "outer_shared_edges": len(loop),
        "patch_faces": len(patch),
        "peaks": peaks,
        "frames": frames,
    }


out = Path(bpy.data.filepath).parent
scene = bpy.context.scene
(body,) = [o for o in scene.objects if o.type == "MESH" and o.find_armature()]
report = {side: inspect(scene, body, out, side) for side in "LR"}
(out / "orbital-audit.json").write_text(json.dumps(report, indent=2))
