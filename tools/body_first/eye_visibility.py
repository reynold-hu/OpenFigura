"""Compare projected eye exposure on two OpenFigura source-mode GLBs.

Use with the character extra. Samples the bind pose with the exported
lid targets, not a full renderer or a substitute for motion collision tests.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from openfigura._vendor import photo_paint
from openfigura.backends.fullbody import load, read


def depth(vertices, triangles, yaw):
    points = Rotation.from_euler("y", yaw, degrees=True).apply(vertices)
    xy = points[:, :2] * [80, -80] + 160
    z = points[:, 2]
    # Keep intersecting triangles even if one vertex lies outside the crop.
    near = (abs(z) <= 4) & (abs(xy - 160) <= 240).all(axis=1)
    tri = triangles[near[triangles].any(axis=1)]
    if not len(tri):
        raise ValueError("Missing eye surface")
    ids, weights = photo_paint.rasterize(xy[tri], z[tri] + 5, (321, 321))
    out = (z[tri[ids]] * weights).sum(axis=2)
    out[ids < 0] = np.inf
    return out


def exposure(path):
    doc, buf = load(path)
    nodes = doc["nodes"]
    parents = {
        child: i for i, node in enumerate(nodes) for child in node.get("children", [])
    }

    def surface(index):
        mesh = doc["meshes"][nodes[index]["mesh"]]
        (p,) = mesh["primitives"]
        vertices = read(doc, buf, p["attributes"]["POSITION"]).astype(float)
        triangles = read(doc, buf, p["indices"]).reshape(-1, 3)
        seen = set()
        while index is not None:
            node = nodes[index]
            if index in seen or any(
                key in node for key in ("matrix", "rotation", "scale")
            ):
                raise ValueError("Expected translation-only OpenFigura bind transforms")
            seen.add(index)
            vertices += node.get("translation", [0, 0, 0])
            index = parents.get(index)
        shapes = {
            name: read(doc, buf, t["POSITION"])
            for name, t in zip(
                mesh.get("extras", {}).get("targetNames", []),
                p.get("targets", []),
                strict=True,
            )
        }
        return vertices, triangles, shapes

    indices = {node.get("name"): i for i, node in enumerate(nodes)}
    (body,) = [i for i, node in enumerate(nodes) if "skin" in node]
    head, faces, targets = surface(body)
    if targets:
        raise ValueError("Body shape keys require evaluated mesh review")
    result = {}
    for side in ("L", "R"):
        globe, tri, _ = surface(indices["Eye." + side])
        center = (globe.max(0) + globe.min(0)) / 2
        radius = np.ptp(globe[:, 0]) / 2
        if not np.isfinite(radius) or radius <= 0:
            raise ValueError("Invalid globe radius")
        ball = (globe - center) / radius
        skin = (head - center) / radius
        lids = [
            surface(indices[prefix + side]) for prefix in ("UpperLid.", "LowerLid.")
        ]
        for yaw in (-32, 0, 32):
            face = depth(skin, faces, yaw)
            visible = {}
            for state in ("Open", "HalfBlink", "Blink"):
                cover = face.copy()
                for pos, lid_tri, shapes in lids:
                    points = pos if state == "Open" else pos + shapes[state]
                    cover = np.minimum(
                        cover, depth((points - center) / radius, lid_tri, yaw)
                    )
                visible[state] = cover
            for angle in (0, 6, -6, 5):
                rotated = Rotation.from_euler("y", angle, degrees=True).apply(ball)
                front = depth(rotated, tri, yaw)
                result[f"{side}/{yaw}/{angle}"] = {
                    state: int(np.count_nonzero(front < cover))
                    for state, cover in visible.items()
                }
    return result


def compare(before, after):
    ratios = {}
    for key, base in before.items():
        if not base["Open"]:
            raise ValueError(f"No visible reference globe at {key}")
        target = after[key]
        ratios[key] = target["Open"] / base["Open"]
    return {
        "open_ratio_range": [min(ratios.values()), max(ratios.values())],
        "closed_visible_pixels": sum(row["Blink"] for row in after.values()),
        "before": before,
        "after": after,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(compare(exposure(args.baseline), exposure(args.candidate)), indent=2)
    )
