"""Opt-in topology/skin pass on an OpenFigura fullbody motion copy."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial.transform import Rotation

from openfigura.backends import fullbody as fb
from openfigura.core.glb_io import pack_glb


def defects(t):
    i, j = t.ravel().astype("i8"), np.roll(t, 1, 1).ravel().astype("i8")
    key = np.minimum(i, j) * (int(t.max()) + 1) + np.maximum(i, j)
    _, count = np.unique(key, return_counts=True)
    return {
        "open_edges": int((count == 1).sum()),
        "overused_edges": int((count > 2).sum()),
        "collapsed_edges": int((i == j).sum()),
    }


def shoes(v, f, w, knee):
    """Follow connected shoes even when toes cross the sagittal plane."""
    t = f[(v[f, 1] < knee * 0.65).all(1)]
    i, j = t.ravel(), np.roll(t, 1, 1).ravel()
    graph = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(v),) * 2)
    _, labels = connected_components(graph, directed=False)
    sums = np.bincount(labels, weights=v[:, 0])
    right = sums[labels] > 0
    fade = fb.ramp((0.65 * knee - v[:, 1]) / (0.25 * knee))
    for start in range(8, 12):
        total = w[:, start] + w[:, start + 7]
        w[:, start] += (total * ~right - w[:, start]) * fade
        w[:, start + 7] = total - w[:, start]


def streams(doc, buf, prim):
    def read(k):
        i = prim["attributes"][k]
        if k in ("WEIGHTS_0", "JOINTS_0"):
            a = doc["accessors"][i]
            b = doc["bufferViews"][a["bufferView"]]
            return np.frombuffer(
                buf, "u1" if k == "JOINTS_0" else "<f4", a["count"] * 4, b["byteOffset"]
            ).reshape(-1, 4)
        return fb.read(doc, buf, i)

    xyz, uv, normals, joints, weights = map(
        read, ("POSITION", "TEXCOORD_0", "NORMAL", "JOINTS_0", "WEIGHTS_0")
    )
    w = np.zeros((len(xyz), 19), "f")
    np.add.at(w, (np.arange(len(xyz))[:, None], joints), weights)
    return (
        xyz,
        uv,
        normals,
        w,
        fb.read(doc, buf, prim["indices"]).reshape(-1, 3).astype("u4"),
    )


def support_plane(p, gap, ankle):
    """Return a low cut above a thin central web only on two broad foot sections."""
    if not gap.any():
        return None
    top = float(p[gap, 1].max())
    low, high = top + 0.02 * ankle, min(top + 0.06 * ankle, 0.18 * ankle)
    if high <= low:
        return None
    # Stay away from existing vertices to avoid sliver faces on the new sole.
    y = p[:, 1]
    levels = np.unique(np.r_[low, y[(y > low) & (y < high)], high])
    i = np.argmax(np.diff(levels))
    cut = float((levels[i] + levels[i + 1]) * 0.5)
    band = p[(y >= cut) & (y < cut + 0.12 * ankle)]
    for sign in (-1, 1):
        foot = band[band[:, 0] * sign > 0]
        if len(foot) < 12 or np.ptp(foot[:, 2]) < ankle:
            return None
    return cut


def sew(xyz, uv, normals, w, f, m, *, trim_support=False):
    import manifold3d as md

    # UV duplicates with different skin fields are independent sleeve seams.
    _, ids, inv = np.unique(
        np.c_[xyz, w], axis=0, return_index=True, return_inverse=True
    )
    target = ids[inv.ravel()]
    source = np.flatnonzero(target != np.arange(len(xyz)))
    height = np.ptp(xyz[:, 1])
    origin = (xyz.max(0) + xyz.min(0)) * 0.5
    origin[1] = xyz[:, 1].min()
    p = (xyz - origin) / height
    properties = np.c_[p, uv, normals, w]
    solid = md.Manifold(
        md.Mesh(properties, f, source.astype("u4"), target[source].astype("u4"))
    )
    # A thin accidental support joining two distinct feet can follow neither leg.
    span = m["leg_x"] * 0.19
    gap = (np.abs(p[:, 0]) < span) & (p[:, 1] < 0.7 * m["ankle"])
    bridge = bool(gap.any() and p[gap, 1].max() < 0.24 * m["ankle"])
    floor = support_plane(p, gap, m["ankle"]) if bridge and trim_support else None
    if floor is not None:
        solid = solid.trim_by_plane((0.0, 1.0, 0.0), floor)
    elif bridge:
        box = md.Manifold.cube((2 * span, 0.4 * m["ankle"], 2), center=True)
        solid = solid - box
    mesh = solid.remove_degenerates().to_mesh()
    data, tri = mesh.vert_properties.copy(), mesh.tri_verts.copy()
    remap = np.arange(len(data))
    remap[mesh.merge_from_vert] = mesh.merge_to_vert
    ids, rev = np.unique(remap, return_inverse=True)
    rev = rev.ravel()
    t = rev[tri]
    v = data[ids, :3].copy()
    field = data[ids, 8:].copy()
    empty = field.sum(1) < 0.5
    if empty.any():
        from scipy.spatial import cKDTree

        if not bridge or (v[empty, 1] > 0.4 * m["ankle"]).any():
            raise ValueError("Unbound surgery vertices")
        dist, near = cKDTree(p).query(v[empty])
        if dist.max() > 0.005:
            raise ValueError("Missing sole skin anchors")
        field[empty] = w[near]
    info = {
        "sole_cut": bridge,
        "support_cut_height": floor,
        "indexed": defects(t),
        "input_faces": len(f),
        "output_faces": len(t),
    }
    if any(info["indexed"].values()):
        raise ValueError("Manifold repair left invalid adjacency")
    if bridge:
        cap = np.linalg.norm(data[:, 5:8], axis=1) < 0.1
        if cap.any():
            from scipy.spatial import cKDTree

            nearby = np.flatnonzero(~cap & (data[:, 1] < m["ankle"]))
            _, ix = cKDTree(data[nearby, :3]).query(data[cap, :3])
            data[cap, 3:5] = data[nearby[ix], 3:5]
            if floor is not None:
                data[cap, 5:8] = (0, -1, 0)
            else:
                data[cap, 5] = -np.sign(data[cap, 0])
        if floor is not None:
            # Ease the feet back towards ground without moving the ankle or rig.
            v[:, 1] -= floor * fb.ramp(1 - v[:, 1] / m["ankle"])
    # Disentangle coincident sheet fans split by Manifold. Move along each
    # fan's own one-ring, keeping UV copies in exact agreement.
    i, j = t.ravel(), np.roll(t, 1, 1).ravel()
    adj = coo_matrix((np.ones(len(i), "f"), (i, j)), shape=(len(v),) * 2).tocsr()
    avg = (adj @ v) / np.maximum(adj.sum(1).A, 1)
    _, revpos, cnt = np.unique(
        v.round(5), axis=0, return_counts=True, return_inverse=True
    )
    same = cnt[revpos.ravel()] > 1
    step = avg - v
    step *= np.minimum(
        0.16, 0.00022 / np.maximum(np.linalg.norm(step, axis=1, keepdims=True), 1e-8)
    )
    v[same] += step[same]
    info["fan_vertices"] = int(same.sum())
    return v, t, field, rev, data, tri, origin, height, info


def matrices(doc, buf, origin, height):
    """Evaluate the original skeleton without editing any animation channel."""
    nodes = doc["nodes"]
    parents = {k: i for i, node in enumerate(nodes) for k in node.get("children", [])}
    offsets = np.array([n["translation"] for n in nodes[1:20]])
    poses = np.tile(np.eye(4), (121, 19, 1, 1))
    poses[:, :, :3, 3] = offsets
    absolute = offsets.copy()
    clip = doc["animations"][0]
    for channel in clip["channels"]:
        n = channel["target"]["node"] - 1
        acc = doc["accessors"][clip["samplers"][channel["sampler"]]["output"]]
        view = doc["bufferViews"][acc["bufferView"]]
        stream = np.frombuffer(
            buf, "<f4", view["byteLength"] // 4, view["byteOffset"]
        ).reshape(121, -1)
        if channel["target"]["path"] == "rotation":
            poses[:, n, :3, :3] = Rotation.from_quat(stream).as_matrix()
        else:
            poses[:, n, :3, 3] = stream
    for n in range(1, 19):
        parent = parents[n + 1] - 1
        poses[:, n] = poses[:, parent] @ poses[:, n]
        absolute[n] += absolute[parent]
    poses[:, :, :3, 3] += (poses[:, :, :3, :3] @ (origin - absolute)[None, :, :, None])[
        ..., 0
    ] - origin
    poses[:, :, :3, 3] /= height
    return poses[:, :, :3].astype("f"), absolute[4]


def condition(v, t, w, m):
    _x, y, _z = v.T
    if m["wrist_width"] / m["neck"] < 0.22:
        # Open a physical clearance on fused, previously capped arms.
        for side, base in ((-1, 5), (1, 12)):
            part = w[:, base : base + 3].sum(1)
            v[:, 0] += side * 0.023 * part * fb.ramp((m["shoulder"] - y) / 0.14)
    shoes(v, t, w, m["knee"])
    j = np.argsort(-w, axis=1)[:, :4].astype("u1")
    wt = np.take_along_axis(w, j, axis=1)
    wt /= wt.sum(1, keepdims=True)
    return j, wt


def finish(
    src,
    dest,
    m,
    reference=None,
    *,
    trim_support=False,
    blink_reference=None,
    blender=None,
):
    if blink_reference and (reference or not blender):
        raise ValueError(
            "A surface blink requires Blender and the original eye surface"
        )
    doc, buf = fb.load(src)
    prim = doc["meshes"][0]["primitives"][0]
    xyz, uv, normals, w, f = streams(doc, buf, prim)
    v, t, field, rev, data, tri, origin, height, info = sew(
        xyz, uv, normals, w, f, m, trim_support=trim_support
    )
    original_labels = field.argmax(1).astype("u1")
    j, wt = condition(v, t, field, m)
    poses, head = matrices(doc, buf, origin, height)
    from .skin_limits import limit_strain

    info["conditioned"] = limit_strain(v, t, j, wt, poses)
    from . import character_eyes as eyes

    detail = np.ones(len(data), "f") if reference else None
    texture = eyes.texture_rgb(doc, buf) if reference else None
    anchors = eyes.locate(
        doc,
        buf,
        v[rev],
        tri,
        data[:, 3:5],
        m["neck"],
        source=reference,
        normals=data[:, 5:8],
        detail=detail,
        texture=texture,
    )
    info["eye_mode"] = "source" if anchors else "preserve"
    replacement = None
    if any(e.get("joined_lash") and e.get("raised_lash") for e in anchors):
        import io

        from PIL import Image

        from openfigura._vendor import photo_paint as pp

        from . import socket_shading

        idx = pp.base_colour_image_index(doc)
        image = doc["images"][idx]
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        raw = buf[start : start + view["byteLength"]]
        cleaned = socket_shading.clean_lashes(
            texture, v[rev], tri, data[:, 3:5], anchors
        )
        if cleaned is not None:
            rgba = np.array(Image.open(io.BytesIO(raw)).convert("RGBA"))
            rgba[:, :, :3] = cleaned
            replacement = pp.encode_png(rgba)
            image["mimeType"] = "image/png"
            texture = cleaned
    eyes.sockets(v, anchors)
    info["eyes"] = anchors
    n = data[:, 5:8]
    eyes.blend_socket_normals(v[rev], n, anchors)
    if any(eye["stylized"] for eye in anchors):
        from . import socket_shading

        socket_shading.prepare(v[rev], tri, data[:, 3:5], n, texture, anchors)
    eyes.ease_sockets(v, t, anchors)
    data[:, :3] = v[rev] * height + origin
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    j[wt == 0] = 0
    attrs = prim["attributes"]
    new = bytearray(buf)
    for k, arr in [
        ("POSITION", data[:, :3]),
        ("NORMAL", n),
        ("TEXCOORD_0", data[:, 3:5]),
        ("JOINTS_0", j[rev]),
        ("WEIGHTS_0", wt[rev]),
        ("indices", tri.ravel()),
    ]:
        idx = prim[k] if k == "indices" else attrs[k]
        acc = doc["accessors"][idx]
        view = doc["bufferViews"][acc["bufferView"]]
        view.update(
            byteOffset=len(new),
            byteLength=arr.nbytes,
            target=34963 if k == "indices" else 34962,
        )
        acc["count"] = len(arr)
        if k == "POSITION":
            acc.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        if k == "indices":
            acc.update(min=[int(arr.min())], max=[int(arr.max())])
        new.extend(arr.tobytes())
    info["topology"] = fb.topology(data[:, :3], tri, j[rev], wt[rev])
    packed = bytearray()
    for view in doc["bufferViews"]:
        start = view.get("byteOffset", 0)
        view["byteOffset"] = len(packed)
        if replacement is not None and view is doc["bufferViews"][image["bufferView"]]:
            packed.extend(replacement)
            view["byteLength"] = len(replacement)
        else:
            packed.extend(new[start : start + view["byteLength"]])
        packed.extend(bytes(-len(packed) % 4))
    new = packed
    doc["buffers"][0]["byteLength"] = len(new)
    if anchors:
        info["cheek_detail_vertices"] = eyes.apply_detail(doc, new, prim, detail)
        eyes.attach(doc, new, anchors, origin, height, head)
    if (
        not np.isfinite(wt).all()
        or not np.allclose(wt.sum(1), 1, atol=1e-5)
        or wt.min() < 0
    ):
        raise ValueError("Invalid adjusted weights")
    if blink_reference:
        from .surface_blink import add_blink

        # Locate on the finished surface, including any change in sole height.
        xyz = data[:, :3]
        extent = np.ptp(xyz[:, 1])
        center = (xyz.max(0) + xyz.min(0)) / 2
        center[1] = xyz[:, 1].min()
        info["surface_blink"] = add_blink(
            doc,
            new,
            (xyz - center) / extent,
            tri,
            data[:, 3:5],
            m["neck"],
            extent,
            blink_reference,
            blender,
            dest.parent,
        )
    with dest.open("xb") as out:
        out.write(pack_glb(doc, new))
    np.savez(
        dest.parent / "labels.npz", labels=original_labels[rev], position=data[:, :3]
    )
    return info
