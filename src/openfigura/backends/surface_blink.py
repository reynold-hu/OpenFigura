"""Optional baked blink on the finished scan. No replacement eye geometry."""

import subprocess
import tempfile
from pathlib import Path

import numpy as np

from openfigura.backends import character_eyes as eyes
from openfigura.backends import fullbody as fb


def motion(v, anchors, f):
    """Vertical compression about a curved contact line in measured eye units."""
    if len(anchors) != 2:
        raise ValueError("Painted blink needs two source-verified eyes")
    shift = np.zeros_like(v)
    for eye in anchors:
        width, height = eye["half_width"], eye["half_height"]
        x, y, z = ((v - eye["center"]) / [width, height, width]).T
        styl = eye["stylized"]
        # Fade into the cheek, temple and layers behind the eye.
        gate = fb.ramp((1.88 - abs(x)) / 0.94) * fb.ramp((1.75 - abs(z)) / 0.96)
        if styl:
            gate *= fb.ramp(
                (
                    np.hypot(v[:, 0], (v[:, 1] - eye["center"][1] + height * 2.22))
                    / width
                    - 1.34
                )
                / 0.8
            )
            gate *= fb.ramp((z + 0.98) / 0.68)
            gate *= fb.ramp((1.62 - abs(x)) / 0.73) + (
                1 - fb.ramp((1.62 - abs(x)) / 0.73)
            ) * fb.ramp((1.4 - y) / 0.66)

        line = -0.16 + 0.14 * np.minimum(x**2, 1.35)
        upper = 1.01 if styl else 1.2
        lower = 1.04 if styl else 1.22
        squeeze = 0.105 if styl else 0.13
        offset = line - (1 - squeeze) * np.clip(y, -lower, upper)
        reach = 2.40 if styl else 3.15
        falloff = np.clip(
            (reach - abs(y)) / (reach - np.where(y > 0, upper, lower)), 0, 1
        )
        shift[:, 1] += height * offset * falloff * gate
    if not np.isfinite(shift).all() or not np.any(shift):
        raise ValueError("Missing blink support")
    # Use the original unique point positions including UV duplicates
    sel = f[(shift[f, 1] != 0).any(1)]
    ids, inv = np.unique(sel, return_inverse=True)
    q, first, rev = np.unique(v[ids], axis=0, return_index=True, return_inverse=True)
    rev = rev.ravel()
    tri = rev[inv.reshape(-1, 3)]
    i, j = np.unique(
        np.sort(
            np.column_stack((tri.ravel(), np.roll(tri, 1, axis=1).ravel())), axis=1
        ),
        axis=0,
    ).T
    d = shift[ids[first], 1].copy()
    free = d != 0
    dy = q[i, 1] - q[j, 1]
    dxz = np.sum((q[i] - q[j])[:, [0, 2]] ** 2, axis=1)
    bound = np.sqrt((1.80**2 - 1) * dxz + 1.80**2 * dy**2)
    # As in orbital_strain.relax, project excessive extensions at the
    # endpoints. Only vertical displacements are free on this surface.
    for _ in range(300):
        diff = dy + d[i] - d[j]
        violation = diff - np.clip(diff, -bound, bound)
        bad = abs(violation) > 1e-7
        if not bad.any():
            break
        a, b = i[bad], j[bad]
        corr = violation[bad]
        movement = np.bincount(b, corr, len(d)) - np.bincount(a, corr, len(d))
        count = np.bincount(b, minlength=len(d)) + np.bincount(a, minlength=len(d))
        d[free] += 0.47 * movement[free] / np.maximum(count[free], 1)
    shift[ids, 1] = d[rev]
    return shift


def attach(doc, buf, delta):
    mesh = doc["meshes"][0]
    if len(mesh["primitives"]) != 1 or "targets" in mesh["primitives"][0]:
        raise ValueError("Expected unmodified painted surface")
    clip = doc["animations"][0]

    def add(arr, kind):
        arr = np.ascontiguousarray(arr, dtype="<f4")
        doc["bufferViews"].append(
            {"buffer": 0, "byteOffset": len(buf), "byteLength": arr.nbytes}
        )
        buf.extend(arr.tobytes())
        ac = {
            "bufferView": len(doc["bufferViews"]) - 1,
            "componentType": 5126,
            "count": len(arr),
            "type": kind,
        }
        if kind == "VEC3":
            ac.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        doc["accessors"].append(ac)
        return len(doc["accessors"]) - 1

    mesh["primitives"][0]["targets"] = [{"POSITION": add(delta, "VEC3")}]
    mesh["weights"] = [0.0]
    mesh.setdefault("extras", {})["targetNames"] = ["Blink"]
    w = np.zeros(121)
    for f in [23, 63, 98]:
        w[f - 2 : f + 7] = [0, 0.45, 1, 1, 1, 0.78, 0.41, 0.13, 0]
    clip["channels"].append(
        {"sampler": len(clip["samplers"]), "target": {"node": 0, "path": "weights"}}
    )
    clip["samplers"].append(
        {
            "input": clip["samplers"][0]["input"],
            "output": add(w, "SCALAR"),
            "interpolation": "LINEAR",
        }
    )
    doc["buffers"][0]["byteLength"] = len(buf)


def add_blink(doc, buf, v, tri, uv, neck, height, reference, blender, out):
    anchors = eyes.locate(doc, buf, v, tri, uv, neck, source=reference)
    delta = motion(v, anchors, tri)
    # Include all faces whose bounds could touch the swept patch. Weld
    # coincident UV corners only for this local calculation.
    moving = delta[:, 1] != 0
    lo = np.minimum(v[moving], (v + delta)[moving]).min(0)
    hi = np.maximum(v[moving], (v + delta)[moving]).max(0)
    cover = (v[tri].min(1) <= hi).all(1) & (v[tri].max(1) >= lo).all(1)
    ids, inv = np.unique(tri[cover], return_inverse=True)
    points, first, rev = np.unique(
        v[ids], axis=0, return_index=True, return_inverse=True
    )
    rev = rev.ravel()
    triangles = rev[inv.reshape(-1, 3)]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        np.savez(
            folder / "patch.npz",
            points=points,
            triangles=triangles,
            moving=moving[ids[first]],
            delta=delta[ids[first], 1],
        )
        with (out / "blink.log").open("xb") as log:
            subprocess.run(
                [
                    blender,
                    "-b",
                    "--factory-startup",
                    "--disable-autoexec",
                    "-t",
                    "3",
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(Path(__file__).with_name("blink_contact.py")),
                    "--",
                    str(folder.resolve()),
                ],
                check=True,
                timeout=180,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        with np.load(folder / "checked.npz", allow_pickle=False) as result:
            delta[ids, 1] = result["delta"][rev]
            before, after = int(result["before"]), int(result["after"])
    if not np.isfinite(delta).all() or np.any(delta[~moving]):
        raise ValueError("Blink changed fixed or invalid points")
    attach(doc, buf, delta * height)
    return {
        "vertices": int(moving.sum()),
        "contact_pairs_before": before,
        "contact_pairs_after": after,
        "source_centers": [e["source_center"] for e in anchors],
    }
