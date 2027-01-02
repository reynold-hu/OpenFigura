"""Blender BVH check and local displacement relaxation on the painted eye patch."""

import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree


def solve(points, triangles, moving, delta):
    # Adapt the nonadjacent triangle test from tools/body_first/orbital_blender.
    # The rest mesh, UVs and pinned neighbours remain fixed. Blend only the
    # scalar displacement, never the underlying vertex positions.
    changed = moving[triangles].any(1)
    factors = (1.0, 0.95, 0.90, 0.85, 0.78, 0.65, 0.5, 0.45, 0.41, 0.25, 0.13, 0.0)
    faces = triangles.tolist()

    def contacts(d):
        hits = set()
        for amount in factors:
            pos = points.copy()
            pos[:, 1] += amount * d
            tree = BVHTree.FromPolygons(pos.tolist(), faces, all_triangles=True)
            hits.update(
                (i, j)
                for i, j in tree.overlap(tree)
                if i < j
                and (changed[i] or changed[j])
                and not set(faces[i]).intersection(faces[j])
            )
        return hits

    hits = contacts(delta)
    start = len(hits)
    for _ in range(8):
        if not hits:
            break
        active = np.unique(triangles[np.array(sorted(hits)).ravel()])
        active = active[moving[active]]
        if not len(active):
            break
        # Fit one common local affine motion through each small neighbourhood.
        # Interpolating that field keeps the ordering of nearby layers.
        for radius in (1, 2, 3):
            near = active
            for _ring in range(radius):
                near = np.unique(triangles[np.isin(triangles, near).any(1)])
            proposal = delta.copy()
            for idx in active:
                xyz = points[near] - points[idx]
                dist = np.linalg.norm(xyz, axis=1)
                local = np.argsort(dist)[:32]
                matrix = np.column_stack((xyz[local], np.ones(len(local))))
                coef = np.linalg.lstsq(matrix, delta[near[local]], rcond=None)[0]
                proposal[idx] = coef[-1]
            for fraction in (0.5, 1.0):
                trial = delta + fraction * (proposal - delta)
                after = contacts(trial)
                if len(after) < len(hits):
                    delta, hits = trial, after
                    break
            else:
                continue
            break
        else:
            break
    print("painted blink contact pairs", start, len(hits), flush=True)
    return delta, start, len(hits)


if __name__ == "__main__":
    folder = Path(sys.argv[-1])
    with np.load(folder / "patch.npz", allow_pickle=False) as data:
        displacement, before, after = solve(**data)
    np.savez(folder / "checked.npz", delta=displacement, before=before, after=after)
