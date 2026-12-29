"""Non-destructive standing humanoid preview for centered, front-facing Pixal scans."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial.transform import Rotation


def load(path):
    with path.open("rb") as f:
        magic, version, size, n, tag = struct.unpack("<4sIII4s", f.read(20))
        if (magic, version, tag) != (b"glTF", 2, b"JSON") or size != path.stat().st_size:
            raise ValueError("Expected GLB2")
        doc = json.loads(f.read(n))
        n, tag = struct.unpack("<I4s", f.read(8))
        buf = f.read(n)
        if tag != b"BIN\0" or len(buf) != n:
            raise ValueError("Invalid BIN chunk")
    return doc, buf


def read(doc, buf, i):
    a = doc["accessors"][i]
    b = doc["bufferViews"][a["bufferView"]]
    if "byteStride" in b or "sparse" in a:
        raise ValueError("Expected dense Pixal data")
    dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]]
    width = {"VEC2": 2, "SCALAR": 1, "VEC3": 3}[a["type"]]
    return np.frombuffer(
        buf, dtype, a["count"] * width, b.get("byteOffset", 0) + a.get("byteOffset", 0)
    ).reshape(-1, width)


def ramp(t):
    u = np.clip(t, 0, 1)
    return u * u * (3 - 2 * u)


def measure(v):
    x, y, z = v.T
    if len(v) < 500 or np.ptp(x) > 0.87 or np.ptp(z) > 0.65:
        raise ValueError("Expected a dense upright standing humanoid")
    # Find the neck valley above the shoulders. Depth gating limits long hair.
    levels = np.arange(0.54, 0.9, 0.005)
    sections = [abs(x[abs(y - h) < 0.005]) for h in levels]
    if any(not len(row) for row in sections):
        raise ValueError("Insufficient scan coverage")
    width = np.array([np.percentile(row, 98) for row in sections])
    neck = float(levels[np.argmin(width)])
    if neck <= 0.54 or neck >= 0.89:
        raise ValueError("Uncertain neck landmark")
    hip = neck * 0.532
    ankle = hip * 0.152
    knee = ankle + (hip - ankle) * 0.49
    shoulder = neck * 0.875
    wrist = neck * 0.551
    elbow = (shoulder + wrist) * 0.5

    def section(h):
        return abs(y - h) < 0.014

    def arm_at(h):
        mask = section(h)
        forward = np.median(z[mask])
        side = mask & (z < forward + 0.044)
        width = np.percentile(abs(x[side]), 98)
        return float(width), float(np.median(z[side & (abs(x) > width * 0.78)]))

    edge, az = arm_at(elbow)
    palm, pz = arm_at(wrist)
    sx, sz = arm_at(shoulder)
    leg = section(ankle + 0.022)
    spread = float(np.median(abs(x[leg])))
    depth = float(np.median(z[leg]))
    if not (0.03 < spread < 0.16 and 0.09 < edge < 0.32 and 0.09 < palm < 0.34):
        raise ValueError("Ambiguous legs or arms: expected a centered standing scan")
    return dict(
        neck=neck,
        hip=hip,
        knee=knee,
        ankle=ankle,
        leg_x=spread,
        leg_z=depth,
        shoulder=shoulder,
        elbow=elbow,
        wrist=wrist,
        arm_width=edge,
        wrist_width=palm,
        shoulder_width=sx,
        arm_z=az,
        wrist_z=pz,
        shoulder_z=sz,
        chest_z=float(np.median(z[section(hip)])),
        head_z=float(np.median(z[section(neck + 0.07) & (abs(x) < 0.06)])),
    )


def skeleton(m):
    attached = 0.0 if m.get("armor") else ramp((0.29 - m["wrist_width"] / m["neck"]) / 0.08)
    names = ["Pelvis", "Spine", "Chest", "Neck", "Head"]
    parents = [-1, 0, 1, 2, 3]
    neck, hip = m["neck"], m["hip"]
    pivots = [[0, h, m["chest_z"]] for h in (hip, hip + 0.035, neck * 0.755, neck * 0.948)]
    pivots.append([0, neck, m["head_z"]])
    for side, k in (("L", -1), ("R", 1)):
        start = len(names)
        names.extend(
            n + "." + side for n in ("UpperArm", "Forearm", "Hand", "Thigh", "Shin", "Foot", "Toe")
        )
        parents.extend([2, start, start + 1, 0, start + 3, start + 4, start + 5])
        pivots.extend(
            [
                [
                    k * m["shoulder_width"] * 0.70,
                    m["shoulder"] - 0.046 * attached,
                    m["shoulder_z"] * (1 - attached) + attached * m["arm_z"] * 0.55,
                ],
                [k * m["arm_width"] * 0.8, m["elbow"], m["arm_z"]],
                [k * m["wrist_width"] * 0.86, m["wrist"], m["wrist_z"]],
            ]
        )
        pivots.extend([[k * m["leg_x"], m[key], m["leg_z"]] for key in ("hip", "knee", "ankle")])
        pivots.append([k * m["leg_x"], m["ankle"] * 0.44, m["leg_z"] - 0.047])
    if m.get("armor"):
        for index, sign in [(9, -1), (16, 1)]:
            pivots[index] = [sign * m["knee_x"], m["knee"], m["knee_z"]]
    return names, parents, np.asarray(pivots)


def jaw_support(points, neck):
    """Find a sustained forward step above the throat on a centered -Z facing scan.

    The width minimum can cross the nose on long-haired figures. Only
    extend head support if the central depth profile independently shows
    a recessed throat and a protruding lower face below this minimum.
    """
    x, y, z = (points / neck).T
    center = (abs(x) < 0.03) & (y > 0.895) & (y < 1.04)
    h, depth = y[center], z[center]
    levels = np.arange(0.90, 1.031, 0.005)
    trace = []
    for level in levels:
        band = depth[abs(h - level) < 0.0026]
        if len(band) < 6:
            return None
        trace.append(np.percentile(band, 6))
    trace = np.asarray(trace)
    # Reject shelves and nose-only steps without sustained facial depth.
    for i in range(5, 18):
        throat = np.median(trace[i - 4 : i])
        chin = np.median(trace[i : i + 5])
        rise = throat - chin
        if (
            rise < 0.033
            or trace[i - 1] - trace[i] < 0.018
            or np.percentile(trace[i : i + 8], 80) > chin + 0.018
            or np.median(trace[-6:]) > chin + 0.022
        ):
            continue
        # Keep the throat mobile behind the mandible and blend into
        # the temples. Do not move the neck joint or edit surface data.
        front = ramp((throat - 0.12 * rise - z) / (0.56 * rise))
        side = ramp((0.113 - abs(x)) / 0.045)
        lower = ramp((y - levels[i] + 0.024) / 0.019)
        return front * side * lower
    return None


def skin(v, faces, m):
    # Collapse UV splits only in the transient distance graph.
    p, rev = np.unique(v.round(5), axis=0, return_inverse=True)
    rev = rev.ravel()
    f = rev[faces]
    a, b = f.ravel(), np.roll(f, 1, axis=1).ravel()
    length = np.linalg.norm(p[a] - p[b], axis=1)
    g = coo_matrix((length, (a, b)), shape=(len(p), len(p))).tocsr()
    adjacency = g + g.T
    adjacency.data[:] = 1
    count = adjacency.sum(axis=1).A1.clip(min=1)
    x, y, z = p.T

    def distance(mask):
        if not mask.any():
            raise ValueError("Missing limb landmarks")
        return dijkstra(g, directed=False, indices=np.flatnonzero(mask), min_only=True)

    neck, hip, knee, ankle = (m[k] for k in ("neck", "hip", "knee", "ankle"))
    upper = ramp((y - hip * 0.91) / (0.27 * hip))
    chest = ramp((y - hip - 0.025) / (0.25 * neck))
    head = ramp((y - neck * 0.915) / (0.096 * neck))
    support = jaw_support(p, neck)
    m["jaw_support_vertices"] = 0 if support is None else int((support > 0.99).sum())
    if support is not None:
        head = np.maximum(head, support)
    w = np.zeros((len(p), 19), dtype=np.float32)
    w[:, 0] = 1 - upper
    w[:, 1] = upper * (1 - chest)
    w[:, 2] = upper * chest * (1 - head)
    w[:, 3] = head * (1 - head) * 0.7
    w[:, 4] = head - w[:, 3]
    trunk = distance((abs(x) < m["arm_width"] * 0.32) & (y > hip) & (y < neck * 0.90))
    for sign, start in ((-1, 5), (1, 12)):
        outer = m["arm_width"]
        palm = m["wrist_width"]
        line = np.interp(y, [m["wrist"], m["elbow"], m["shoulder"]], [palm, outer, m["shoulder_width"]])
        low = m["wrist"] - 0.105 * neck
        hand = distance((sign * x > palm * 0.81) & (y < m["wrist"] + 0.02) & (y > low))
        with np.errstate(invalid="ignore"):
            arm = np.nan_to_num(ramp(0.5 + (trunk - hand + 0.025) / (0.23 * neck)))
        # Keep long hair and central coat away from arm joints.
        ratio = sign * x / line
        spread = np.clip((palm / neck - 0.19) / 0.17, 0, 1)
        seam = 0.66 - 0.14 * spread
        arm = np.maximum(arm, ramp((ratio - seam) / 0.21))
        # Narrow stance: use relative distances to the chest and hand.
        attached = ramp((0.29 - palm / neck) / 0.08)
        boundary = 0.65 + 0.15 * ramp((m["elbow"] - y) / 0.21)
        arm = arm * (1 - attached) + attached * ramp((ratio - boundary + 0.08) / 0.29)
        arm *= ramp((ratio - seam + 0.075) / 0.21) * ramp((y - low) / 0.038)
        arm *= ramp((neck * 0.948 - y) / (0.132 * neck))
        arm *= ramp((m["arm_z"] + 0.113 - z) / 0.061)
        arm *= 1 - attached * ramp((z - 0.013) / 0.039)
        for _ in range(110):
            arm = 0.55 * arm + 0.45 * (adjacency @ arm) / count
        arm *= ramp((ratio - seam + 0.065) / 0.15) * ramp((y - low + 0.01) / 0.025)
        # For closed stances the graph cut below assigns sleeve weights.
        arm *= 1 - attached
        # Distal hands with clear lateral separation cannot be leg or hip.
        if palm / neck >= 0.29:
            arm = np.maximum(
                arm,
                ramp((ratio - 0.71) / 0.12)
                * ramp((y - low + 0.04) / 0.035)
                * ramp((m["elbow"] - y) / 0.055),
            )
        w[:, :5] *= 1 - arm[:, None]
        fore = ramp((m["elbow"] + 0.09 * neck - y) / (0.18 * neck))
        distal = ramp((m["wrist"] + 0.043 * neck - y) / (0.09 * neck))
        w[:, start] = arm * (1 - fore)
        w[:, start + 1] = arm * fore * (1 - distal)
        w[:, start + 2] = arm * fore * distal
    legs = ramp((hip * 1.11 - y) / (0.35 * hip))
    legs *= 1 - w[:, 5:].sum(1)
    w[:, :5] *= (1 - ramp((hip * 1.11 - y) / (0.35 * hip)))[:, None]
    # A long hem blends the two legs; ankle weights become unilateral.
    width = np.percentile(abs(x[abs(y - knee) < 0.01]), 95)
    hem = ramp((width / m["leg_x"] - 1.98) / 0.5)
    split = m["leg_x"] * (0.33 + hem * 1.12 * ramp((y - ankle * 1.6) / knee))
    shin = ramp((knee + 0.21 * hip - y) / (0.42 * hip))
    foot = ramp((ankle * 1.55 - y) / (0.85 * ankle))
    toe = ramp((m["leg_z"] - 0.028 - z) / 0.042)
    # Smooth the split on connected skirt panels and retain lateral
    # dominance near the ankles.
    split = np.maximum(split, m["leg_x"] * (0.50 + 1.9 * hem * ramp((y - ankle * 1.55) / (0.53 * knee))))
    for sign, start in ((-1, 8), (1, 15)):
        amount = legs * ramp(0.5 + 0.5 * sign * x / split)
        w[:, start] = amount * (1 - shin)
        w[:, start + 1] = amount * shin * (1 - foot)
        w[:, start + 2] = amount * shin * foot * (1 - toe)
        w[:, start + 3] = amount * shin * foot * toe
    # Diffuse across the welded adjacency, keeping the unmodified rest mesh.
    for col in range(w.shape[1]):
        if not w[:, col].any():
            continue
        for _ in range(12):
            w[:, col] = 0.4 * w[:, col] + 0.6 * (adjacency @ w[:, col]) / count
    # Preserve the head and neck. Diffuse steep transitions below the
    # shoulders on open stances, with no cross-surface nearest neighbours.
    if m["wrist_width"] / neck >= 0.29:
        blend = ramp((m["shoulder"] + 0.015 - y) / 0.045) * ramp((y - hip * 0.8) / (hip * 0.18)) * 0.55
        ids = np.flatnonzero(blend)
        local = adjacency[ids].astype(np.float32)
        rate = blend[ids, None].astype(np.float32)
        avg = (rate / count[ids, None]).astype(np.float32)
        for _ in range(72):
            w[ids] = w[ids] * (1 - rate) + avg * (local @ w)
    j = np.argsort(-w, axis=1)[:, :4]
    w = np.take_along_axis(w, j, axis=1)
    w /= w.sum(axis=1)[:, None]
    return j[rev].astype("u1"), w[rev].astype("<f4")


def optimal_cut(v, faces, center, prior, sign, m):
    """Find a short cut around fused regions, respecting disconnected shells."""
    from scipy.sparse.csgraph import maximum_flow, breadth_first_order

    x, y, z = center.T
    scope = np.flatnonzero((sign * x > 0.035) & (y > m["hip"] * 0.69) & (y < m["neck"] * 0.86))
    n = len(scope)
    _, ids = np.unique(v.round(5), axis=0, return_inverse=True)
    t = ids.ravel()[faces[scope]]
    a, b = t.ravel(), np.roll(t, 1, axis=1).ravel()
    key = np.minimum(a, b) * np.int64(len(v)) + np.maximum(a, b)
    order = np.argsort(key)
    adj = order[1:][np.diff(key[order]) == 0] // 3
    oth = order[:-1][np.diff(key[order]) == 0] // 3
    # Smooth segmentation through UV islands using the face dual graph.
    core = (
        (sign * x[scope] > 0.84 * m["wrist_width"])
        & (z[scope] < 0.025)
        & (y[scope] > m["hip"] * 0.83)
        & (y[scope] < m["neck"] * 0.802)
    )
    inner = (sign * x[scope] < 0.065) | (y[scope] < m["hip"] * 0.76) | (z[scope] > 0.049)
    yes = np.where(core, 200, np.where(prior[scope], 5, 0))
    no = np.where(inner, 200, np.where(prior[scope], 0, 3))
    cap = np.full(len(adj), 92)
    ii = np.arange(n)
    graph = coo_matrix(
        (
            np.r_[cap, cap, yes, no],
            (np.r_[adj, oth, ii * 0 + n, ii], np.r_[oth, adj, ii, ii * 0 + n + 1]),
        ),
        shape=(n + 2, n + 2),
    ).tocsr()
    flow = maximum_flow(graph, n, n + 1)
    residual = graph - flow.flow
    residual.eliminate_zeros()
    part = breadth_first_order(residual, n, return_predecessors=False)
    mask = np.zeros(len(faces), bool)
    mask[scope[part[part < n]]] = True
    return mask


def cut_loops(v, faces, mask, lookup, sign):
    """Trace only newly exposed directed edges, welding UV seams for traversal."""
    _, ids = np.unique(v.round(5), axis=0, return_inverse=True)
    ids = ids.ravel()
    a, b = faces.ravel(), np.roll(faces, -1, axis=1).ravel()
    u, r = ids[a], ids[b]
    key = np.minimum(u, r) * np.int64(len(v)) + np.maximum(u, r)
    order = np.argsort(key)
    left = order[:-1][np.diff(key[order]) == 0]
    right = order[1:][np.diff(key[order]) == 0]
    use = mask[left // 3] != mask[right // 3]
    arm = np.where(mask[left[use] // 3], left[use], right[use])
    coat = np.where(mask[left[use] // 3], right[use], left[use])
    graph = {}
    for edge, other in zip(arm, coat):
        if u[edge] in graph or u[edge] != r[other]:
            raise ValueError("Ambiguous sleeve seam")
        graph[u[edge]] = (r[edge], lookup[a[edge]], b[other])
    loops = []
    while graph:
        start = pt = next(iter(graph))
        chain = []
        while pt in graph:
            pt, outer, inner = graph.pop(pt)
            chain.append((outer, inner))
            if pt == start:
                break
        if pt != start or len(chain) < 3:
            raise ValueError("Open sleeve boundary")
        loops.append((sign, np.array(chain, dtype=int)))
    return loops


def close_panels(loops, v, joints, weights):
    """Zip opposite perimeter arcs with a recessed midline on each side."""
    extra = []
    js = []
    ws = []
    added = []
    for sign, chain in loops:
        # A shoulder loop with identical weights is already closed.
        if np.allclose(weights[chain[:, 0]], weights[chain[:, 1]]) and np.array_equal(
            joints[chain[:, 0]], joints[chain[:, 1]]
        ):
            continue
        for side in range(2):
            loop = chain[:, side]
            # UV duplicates correspond to coincident positions.
            pos = v[loop]
            axis = np.linalg.svd(pos - pos.mean(0), full_matrices=False)[2][0]
            loop = np.roll(loop, -int(np.argmax(pos @ axis)))
            end = int(np.argmin(v[loop] @ axis))
            if end == 0:
                continue
            left, right = loop[: end + 1], np.r_[loop[:1], loop[: end - 1 : -1]]
            i = j = 0
            prev = loop[0]
            while i + 1 < len(left) or j + 1 < len(right):
                a, b = left[i], right[j]
                dl = np.linalg.norm(v[left[i + 1]] - v[b]) if i + 1 < len(left) else np.inf
                dr = np.linalg.norm(v[right[j + 1]] - v[a]) if j + 1 < len(right) else np.inf
                if dl <= dr:
                    i += 1
                else:
                    j += 1
                c, d = left[i], right[j]
                if c == d:
                    mid = c
                else:
                    mid = len(v) + len(extra)
                    inset = min(0.002, 0.09 * np.linalg.norm(v[c] - v[d]))
                    extra.append((c, d, 0.5, sign * inset * (1 if side == 0 else -1)))
                    mix = np.bincount(
                        joints[[c, d]].ravel(), weights=weights[[c, d]].ravel(), minlength=19
                    )
                    top = np.argsort(-mix)[:4]
                    js.append(top)
                    ws.append(mix[top] / mix[top].sum())
                for tri in ((a, c, prev), (prev, c, mid), (b, prev, d), (prev, mid, d)):
                    if len(set(tri)) == 3:
                        added.append(tri if side else tri[::-1])
                prev = mid
    if extra:
        joints = np.vstack((joints, np.asarray(js, "u1")))
        weights = np.vstack((weights, np.asarray(ws, "<f4")))
    return np.asarray(added, "<u4"), extra, joints, weights


def patch_streams(doc, raw, prim, v, added, ix, vertices, joints, weights):
    """Duplicate only hidden-face corners to keep atlas borders disjoint."""
    xyz = read(doc, raw, prim["attributes"]["POSITION"])[ix]
    height = np.ptp(xyz[:, 1])
    a, b, t, offset = np.asarray(vertices).T
    a, b = a.astype(int), b.astype(int)
    centers = xyz[a] + (xyz[b] - xyz[a]) * t[:, None]
    centers[:, 0] += offset * height
    xyz = np.vstack((xyz, centers.astype("f")))
    # Pick a nearby representative fabric color in the original texture.
    from PIL import Image
    from io import BytesIO

    mat = doc["materials"][prim["material"]]["pbrMetallicRoughness"]
    tex = doc["textures"][mat["baseColorTexture"]["index"]]
    view = doc["bufferViews"][doc["images"][tex["source"]]["bufferView"]]
    start = view.get("byteOffset", 0)
    with Image.open(BytesIO(raw[start : start + view["byteLength"]])) as im:
        image = np.asarray(im.convert("RGB"))
    uv = read(doc, raw, prim["attributes"]["TEXCOORD_0"])
    x, y, z = v.T
    region = (abs(x) < 0.072) & (y > 0.44) & (y < 0.63) & (z < -0.04)
    samples = uv[region]
    if not len(samples):
        raise ValueError("Missing fabric samples")
    colors = image[
        (samples[:, 1] * len(image)).astype(int) % len(image),
        (samples[:, 0] * image.shape[1]).astype(int) % image.shape[1],
    ].astype(float)
    target = np.percentile(colors, 55, axis=0)
    sample = samples[np.argmin(np.linalg.norm(colors - target, axis=1))]
    ids, local = np.unique(added, return_inverse=True)
    normals = np.zeros_like(xyz)
    a, b, c = xyz[added].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(normals, added[:, k], normal)
    normals = normals[ids]
    magnitude = np.linalg.norm(normals, axis=1)
    normals[magnitude < 1e-12] = [1, 0, 0]
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    keep = len(ix)
    ids_all = np.r_[np.arange(keep), ids]
    streams = {
        "POSITION": xyz[ids_all].astype("<f4"),
        "NORMAL": np.vstack((read(doc, raw, prim["attributes"]["NORMAL"])[ix], normals)).astype("<f4"),
        "TEXCOORD_0": np.vstack((uv[ix], np.tile(sample, (len(ids), 1)))).astype("<f4"),
    }
    return streams, (local.reshape(-1, 3) + keep).astype("<u4"), joints[ids_all], weights[ids_all]


def split_sleeves(doc, raw, prim, points, faces, v, m, joints, weights, add):
    if m["wrist_width"] / m["neck"] > 0.22:
        return 0
    # Resolve shared sleeve/coat vertices without changing any rest triangle.
    center = v[faces].mean(axis=1)
    x, y, z = center.T
    remap = faces.copy()
    duplicates = []
    seam_pairs = []
    count = len(v)
    for sign, start in ((-1, 5), (1, 12)):
        levels = np.linspace(m["hip"] * 0.78, m["neck"] * 0.81, 38)
        boundary = []
        middle = []
        for h in levels:
            sl = (abs(v[:, 1] - h) < 0.007) & (v[:, 2] < 0.045) & (sign * v[:, 0] > 0)
            edge = np.percentile(sign * v[sl, 0], 99)
            boundary.append(edge)
            middle.append(np.median(v[sl & (sign * v[:, 0] > edge - 0.015), 2]))

        def labels(q):
            u, h, t = q.T
            radius = 0.018 + 0.010 * ramp((h - m["hip"]) / 0.10)
            outer = np.interp(h, levels, boundary)
            depth = np.interp(h, levels, middle)
            edge = outer - 2 * radius
            distal = ramp((m["wrist"] - h) / 0.10)
            lateral = sign * u
            # Anterior hand and forearm follow the outer envelope.
            sep = edge + 0.011 - 0.011 * distal + np.maximum(0, t - depth) * 0.45
            return (
                (lateral > sep) & (t < depth + 0.039) & (h > m["hip"] * 0.806) & (h < m["neck"] * 0.86)
            )

        mask = optimal_cut(v, faces, center, labels(center), sign, m)
        zone = (y < m["neck"] * 0.86) & (sign * x > 0)
        shared = np.intersect1d(np.unique(faces[mask]), np.unique(faces[zone & ~mask]))
        shared = shared[v[shared, 1] < m["neck"] * 0.857]
        ids = np.unique(faces[mask])
        ids = ids[v[ids, 1] < m["neck"] * 0.857]
        lookup = np.arange(len(v))
        lookup[shared] = count + np.arange(len(shared))
        remap[mask] = lookup[faces[mask]]
        seam_pairs.extend(cut_loops(v, faces, mask, lookup, sign))
        duplicates.extend(shared)
        count += len(shared)
        body = np.setdiff1d(np.unique(faces[zone & ~mask]), np.setdiff1d(ids, shared))
        body = body[v[body, 1] < m["neck"] * 0.857]

        arm = (joints[body] >= start) & (joints[body] < start + 3)

        # Redistribute arm weights to the garment support at the same height.
        for k in range(4):
            idx = body[arm[:, k]]
            joints[idx, k] = np.where(v[idx, 1] > m["hip"], 1, 0)
        js = np.zeros((len(ids), 4), "u1")
        ws = np.zeros((len(ids), 4), "<f4")
        fore = ramp((m["elbow"] + 0.09 * m["neck"] - v[ids, 1]) / (0.18 * m["neck"]))
        distal = ramp((m["wrist"] + 0.043 * m["neck"] - v[ids, 1]) / (0.09 * m["neck"]))
        js[:, :] = [start, start + 1, start + 2, 2]
        ws[:, :3] = np.column_stack((1 - fore, fore * (1 - distal), fore * distal))
        fade = ramp((v[ids, 1] - m["neck"] * 0.700) / (0.145 * m["neck"]))
        ws[:, :3] *= 1 - fade[:, None]
        ws[:, 3] = fade
        if len(shared):
            joints = np.vstack((joints, np.zeros((len(shared), 4), "u1")))
            weights = np.vstack((weights, np.zeros((len(shared), 4), "<f4")))
        joints[lookup[ids]] = js
        weights[lookup[ids]] = ws
    ix = np.r_[np.arange(len(v)), np.array(duplicates, dtype=int)]
    if not np.array_equal(ix[remap], faces):
        raise ValueError("Rest remap changed triangles")
    added, vertices, joints, weights = close_panels(seam_pairs, v[ix], joints, weights)
    if not len(added):
        raise ValueError("No sleeve seam found")
    streams, added, joints, weights = patch_streams(
        doc, raw, prim, v, added, ix, vertices, joints, weights
    )
    remap = np.concatenate((remap, added))
    for name, index in list(prim["attributes"].items()):
        a = doc["accessors"][index]
        attr = streams[name]
        prim["attributes"][name] = add(attr, a["type"], a["componentType"])
        if name == "POSITION":
            doc["accessors"][-1].update(min=attr.min(0).tolist(), max=attr.max(0).tolist())
    prim["indices"] = add(remap.astype("<u4").ravel(), "SCALAR", 5125)
    return len(duplicates), joints, weights, len(added), len(seam_pairs)


def topology(v, faces, joints, weights):
    # Include skin weights so edges that open under deformation remain visible.
    fields = np.zeros((len(v), 19), "f")
    for i in range(4):
        np.add.at(fields, (np.arange(len(v)), joints[:, i]), weights[:, i])
    _, ids = np.unique(np.c_[v.round(5), fields.round(4)], axis=0, return_inverse=True)
    t = ids.ravel()[faces]
    a, b = t.ravel(), np.roll(t, -1, axis=1).ravel()
    key = np.minimum(a, b) * np.int64(len(v)) + np.maximum(a, b)
    _, count = np.unique(key, return_counts=True)
    return dict(
        open_edges=int((count == 1).sum()),
        overused_edges=int((count > 2).sum()),
        collapsed_edges=int((a == b).sum()),
    )


def armor_measure(v):
    """Estimate limb axes from gaps in a frontal silhouette, in units of height."""
    x, y, z = v.T
    if not (0.25 < np.ptp(x) < 0.94 and np.ptp(z) < 0.72):
        raise ValueError("Expected an upright biped in a front view")

    def band(h):
        return abs(y - h) < 0.007

    def spread(h):
        values = abs(x[band(h)])
        if not len(values):
            raise ValueError("Missing scan band")
        return np.percentile(values, 98)

    def valley(low, high):
        levels = np.arange(low, high, 0.005)
        return float(levels[np.argmin([spread(h) for h in levels])])

    # Leg and arm separations may only be visible above the heavy hip plates.
    gaps = []
    for h in np.arange(0.45, 0.85, 0.005):
        xs = abs(x[band(h)])
        if not len(xs):
            continue
        # Bridge small disconnected details but not the arm/torso gap.
        hist = np.histogram(xs, bins=np.arange(0, 0.502, 0.004))[0]
        occupied = np.flatnonzero(hist > 1)
        candidates = [
            (a, b)
            for a, b in zip(occupied, occupied[1:])
            if b - a >= 3 and a >= 8 and b <= occupied[-1] - 5 and b >= 20
        ]
        if candidates:
            a, b = max(candidates, key=lambda k: k[1] - k[0])
            gaps.append((h, 0.004 * (a + b + 1) / 2, 0.004 * (b + occupied[-1] + 1) / 2))
    if len(gaps) < 4:
        raise ValueError("Cannot locate arm/torso gap")
    bands = np.array(gaps)
    shoulder = float(np.clip(bands[:, 0].max() + 0.035, 0.73, 0.85))
    hip = float(np.clip(shoulder - 0.217, 0.535, 0.615))

    # Use local pinches of the arm silhouette as connector estimates.
    def pinch(low, high, expected):
        choices = []
        for h in np.arange(low, high, 0.005):
            side = band(h) & (abs(x) > np.interp(h, bands[:, 0], bands[:, 1]))
            if side.sum() < 24:
                continue
            u = abs(x[side])
            thickness = np.percentile(u, 96) - np.percentile(u, 4)
            choices.append((thickness + 0.26 * abs(expected - h), float(h)))
        return min(choices)[1] if choices else float(expected)

    elbow = pinch(shoulder - 0.145, shoulder - 0.085, shoulder - 0.118)
    wrist = pinch(elbow - 0.178, elbow - 0.105, elbow - 0.132)
    neck = float(np.clip(valley(shoulder + 0.025, 0.95), shoulder + 0.04, 0.935))
    knee = valley(hip * 0.54, hip * 0.63)
    ankle = valley(0.065, 0.115)

    def center(h, arm=False):
        mask = band(h)
        if arm:
            mask &= abs(x) > np.interp(h, *bands[:, :2].T)
            if not mask.any():
                nearest = int(np.argmin(abs(bands[:, 0] - h)))
                if abs(bands[nearest, 0] - h) < 0.04:
                    mask = band(bands[nearest, 0]) & (abs(x) > bands[nearest, 1])
        if not mask.any():
            raise ValueError("Missing arm or leg section")
        return float(np.median(abs(x[mask]))), float(np.median(z[mask]))

    sx, sz = center(shoulder - 0.022, True)
    ex, ez = center(elbow, True)
    wx, wz = center(wrist, True)
    kx, kz = center(knee)
    ax, az = center(ankle)
    if min(ex, wx) < 0.09 or ax < 0.025:
        raise ValueError("Ambiguous arm or ankle")

    def depth(h):
        mask = band(h) & (abs(x) < 0.06)
        return float(np.median(z[mask])) if mask.any() else 0.0

    return dict(
        neck=neck,
        hip=hip,
        knee=knee,
        ankle=ankle,
        leg_x=ax,
        leg_z=az,
        knee_x=kx,
        knee_z=kz,
        shoulder=shoulder,
        elbow=elbow,
        wrist=wrist,
        arm_width=ex / 0.8,
        wrist_width=wx / 0.86,
        shoulder_width=sx / 0.7,
        arm_z=ez,
        wrist_z=wz,
        shoulder_z=sz,
        chest_z=depth(0.72),
        head_z=depth(0.93),
        arm_sections=bands.tolist(),
        # Wide, raised collars leave little travel for a recessed sensor.
        # Limit only neck articulation. Keep the head/trunk audit and
        # arm, leg, pelvis and torso rotations identical.
        neck_travel=1.0
        if spread(neck) <= spread(0.97)
        else float(np.clip(spread(0.97) / max(spread(neck - 0.018), 0.001), 0.2, 1.0)),
        armor=True,
    )


def distal_components(graph, points, elbow, shoulder, seams, levels):
    """Find hands below the shoulder cut even when a hip plate obscures the silhouette."""
    from scipy.sparse.csgraph import connected_components

    x, y, _ = points.T
    ceiling = (shoulder + elbow) / 2
    selected = np.flatnonzero(y < ceiling)
    _, labels = connected_components(graph[selected][:, selected], directed=False)
    result = {}
    for sign in (-1, 1):
        anchors = (sign * x[selected] > np.interp(y[selected], levels, seams)) & (
            abs(y[selected] - elbow) < 0.018
        )
        if not anchors.any():
            raise ValueError("Missing forearm component")
        anchored = labels[anchors]
        main = np.bincount(anchored).argmax()
        group = selected[labels == main]
        if y[group].min() < 0.25 or np.min(sign * x[group]) <= 0:
            raise ValueError("Arm fused to torso or legs below shoulder")
        mask = np.zeros(len(y), bool)
        mask[group] = True
        result[sign] = mask
    return result


def armor_skin(v, faces, m):
    """Seed distal limb components, soften only around the hinge bands."""
    p, rev = np.unique(v.round(5), axis=0, return_inverse=True)
    rev = rev.ravel()
    t = rev[faces]
    i, j = t.ravel(), np.roll(t, 1, axis=1).ravel()
    graph = coo_matrix((np.linalg.norm(p[i] - p[j], axis=1), (i, j)), shape=(len(p), len(p))).tocsr()
    x, y, z = p.T
    levels, seams, axes = np.asarray(m["arm_sections"]).T
    shoulder, elbow, wrist = (m[k] for k in ("shoulder", "elbow", "wrist"))
    hip, knee, ankle = (m[k] for k in ("hip", "knee", "ankle"))
    w = np.zeros((len(p), 19), "f")
    high = ramp((y - hip - 0.005) / 0.065)
    chest = ramp((y - hip - 0.052) / 0.065)
    head = ramp((y - m["neck"] + 0.063) / 0.073)
    w[:, 0] = 1 - high
    w[:, 1] = high * (1 - chest)
    w[:, 2] = high * chest * (1 - head)
    w[:, 3] = 0.6 * head * (1 - head)
    w[:, 4] = head - w[:, 3]
    mid = abs(x) < min(0.06, m["leg_x"] * 0.64)
    trunk = dijkstra(
        graph, directed=False, indices=np.flatnonzero(mid & (y > 0.48) & (y < shoulder)), min_only=True
    )
    # If the frontal gap disappears before the wrist, a side-only
    # classifier would attach lateral hip plates to the hand.
    obscured = levels.min() > wrist
    parts = distal_components(graph, p, elbow, shoulder, seams, levels) if obscured else {}
    if obscured:
        # Estimate shoulder abduction needed for a hand to pass the widest
        # hip plate. Keep an additional allowance for the fore/aft swing.
        hands = parts[-1] | parts[1]
        belt = (y < wrist + 0.035) & (y > wrist - 0.10)
        if not (belt & hands).any() or not (belt & ~hands).any():
            raise ValueError("Cannot measure hand clearance")
        gap = np.percentile(abs(x[belt & ~hands]), 99) - np.percentile(abs(x[belt & hands]), 5)
        m["clearance_angle"] = float(np.degrees(np.arctan2(max(0, gap + 0.026), shoulder - wrist)))
    for sign, start in [(-1, 5), (1, 12)]:
        seed = (sign * x > np.interp(y, levels, seams)) & (abs(y - elbow) < 0.028)
        if not seed.any():
            raise ValueError("No elbow seed")
        path = dijkstra(graph, directed=False, indices=np.flatnonzero(seed), min_only=True)
        boundary = np.interp(y, levels, seams)
        outer = sign * x - boundary
        side = ramp(0.5 + outer / 0.055)
        with np.errstate(invalid="ignore"):
            attached = np.nan_to_num(ramp((trunk - path + 0.04) / 0.12))
        arm = np.maximum(side * attached, ramp(0.5 + outer / 0.082))
        arm *= ramp((y - wrist + 0.188) / 0.035) * ramp((shoulder + 0.088 - y) / 0.135)
        arm *= ramp((sign * x - 0.045) / 0.055)
        if obscured:
            mix = ramp(((shoulder + elbow) / 2 - y) / 0.055)
            arm = arm * (1 - mix) + parts[sign] * mix
        w[:, :5] *= 1 - arm[:, None]
        fore = ramp((elbow + 0.032 - y) / 0.064)
        hand = ramp((wrist + 0.023 - y) / 0.046)
        w[:, start] = arm * (1 - fore)
        w[:, start + 1] = arm * fore * (1 - hand)
        w[:, start + 2] = arm * fore * hand
    legs = ramp((hip + 0.056 - y) / 0.159) * ramp(
        (abs(x) + np.maximum(0, hip - 0.027 - y) - 0.004) / 0.065
    )
    remaining = 1 - w[:, 5:].sum(1)
    w[:, :5] *= 1 - legs[:, None]
    for sign, start in [(-1, 8), (1, 15)]:
        amount = remaining * legs * ramp(0.5 + sign * x / (0.044 + 0.102 * ramp((y - knee) / 0.18)))
        lower = ramp((knee + 0.043 - y) / 0.086)
        foot = ramp((ankle + 0.033 - y) / 0.066)
        toe = ramp((m["leg_z"] - 0.032 - z) / 0.047)
        w[:, start] = amount * (1 - lower)
        w[:, start + 1] = amount * lower * (1 - foot)
        w[:, start + 2] = amount * lower * foot * (1 - toe)
        w[:, start + 3] = amount * lower * foot * toe
    adj = graph + graph.T
    adj.data[:] = 1
    degree = adj.sum(axis=1).A1.clip(min=1)
    for k in range(19):
        for _ in range(58):
            w[:, k] = 0.5 * w[:, k] + 0.5 * (adj @ w[:, k]) / degree
    # Limit residual weight spikes on short mesh edges. Use the welded
    # graph, not 3D nearest neighbours across the interior of the armor.
    i, j = graph.nonzero()
    distance = np.linalg.norm(p[i] - p[j], axis=1)
    for k in range(19):
        field = w[:, k]
        if not field.any():
            continue
        changing = abs(field[i] - field[j]) > 0.0001
        left, right = i[changing], j[changing]
        limits = distance[changing] * 9
        for _ in range(18):
            delta = field[right] - field[left]
            active = abs(delta) > limits
            if not active.any():
                break
            step = np.sign(delta[active]) * (abs(delta[active]) - limits[active]) * 0.42
            total = np.zeros(len(field))
            cnt = np.zeros(len(field))
            for idx, update in ((left[active], step), (right[active], -step)):
                np.add.at(total, idx, update)
                np.add.at(cnt, idx, 1)
            changed = cnt > 0
            field[changed] += total[changed] / cnt[changed]
    # The same hip panel may contain many tiny triangles near a bevel.
    # Blend with a spatially smooth pelvic field to avoid high gradients
    # caused by large variations in local vertex density.
    s = ramp((hip + 0.055 - y) / 0.165) * ramp((abs(x) + np.maximum(0, hip - 0.027 - y) - 0.004) / 0.065)
    right = ramp(0.5 + x / (0.044 + 0.102 * ramp((y - knee) / 0.18)))
    mix = ramp((0.17 - abs(x)) / 0.056) * ramp((0.084 - abs(y - hip + 0.047)) / 0.028)
    if obscured:
        # Spread rotation across the full pelvic shell, including the
        # lateral plates behind the hands. The center guard is driven
        # primarily by the pelvis rather than both thighs.
        radius = np.clip(m["leg_x"], 0.07, 0.18)
        s = ramp((hip + 0.066 - y) / 0.185) * ramp(
            (abs(x) + np.maximum(0, hip - 0.046 - y)) / (1.08 * radius)
        )
        right = ramp(0.5 + x / (1.5 * radius))
        mix = ramp((0.137 - abs(y - hip + 0.034)) / 0.046)
    mix *= 1 - np.clip(w[:, 5:8].sum(1) + w[:, 12:15].sum(1), 0, 1)
    w *= 1 - mix[:, None]
    w[:, 0] += mix * (1 - s)
    w[:, 8] += mix * s * (1 - right)
    w[:, 15] += mix * s * right
    ids = np.argsort(-w, axis=1)[:, :4]
    weights = np.take_along_axis(w, ids, axis=1)
    weights /= weights.sum(axis=1, keepdims=True)
    return ids[rev].astype("u1"), weights[rev].astype("<f4")


def run(src, dest, profile="humanoid"):
    doc, raw = load(src)
    if doc["nodes"] != [{"mesh": 0}] or len(doc["meshes"][0]["primitives"]) != 1 or "skins" in doc:
        raise ValueError("Expected static single-node Pixal GLB")
    prim = doc["meshes"][0]["primitives"][0]
    if (
        prim.get("mode", 4) != 4
        or "targets" in prim
        or "animations" in doc
        or set(prim["attributes"]) != {"NORMAL", "TEXCOORD_0", "POSITION"}
    ):
        raise ValueError("Expected static triangulated POSITION/NORMAL/TEXCOORD_0 input")
    points = read(doc, raw, prim["attributes"]["POSITION"])
    faces = read(doc, raw, prim["indices"]).reshape(-1, 3).astype("<u4")
    origin = (points.max(0) + points.min(0)) / 2
    origin[1] = points[:, 1].min()
    height = np.ptp(points[:, 1])
    if not np.isfinite(points).all() or height <= 0 or len(faces) == 0 or faces.max() >= len(points):
        raise ValueError("Invalid scan geometry")
    v = (points - origin) / height
    if profile == "armor":
        m = armor_measure(v)
        joints, weights = armor_skin(v, faces, m)
    elif profile == "humanoid":
        m = measure(v)
        joints, weights = skin(v, faces, m)
    else:
        raise ValueError("Expected armor or humanoid")
    buf = bytearray(raw)

    def add(arr, kind, ctype=5126):
        offset = len(buf)
        buf.extend(arr.tobytes())
        buf.extend(bytes(-len(buf) % 4))
        views = doc["bufferViews"]
        views.append(dict(buffer=0, byteOffset=offset, byteLength=arr.nbytes))
        a = dict(bufferView=len(views) - 1, componentType=ctype, count=len(arr), type=kind)
        if kind == "SCALAR":
            a.update(min=[float(arr.min())], max=[float(arr.max())])
        doc["accessors"].append(a)
        return len(doc["accessors"]) - 1

    split = profile == "humanoid" and split_sleeves(
        doc, raw, prim, points, faces, v, m, joints, weights, add
    )
    seams = patches = loops = 0
    if split:
        seams, joints, weights, patches, loops = split
    # Canonical glTF padding. Nonzero indices on zero-weight slots trigger
    # ACCESSOR_JOINTS_USED_ZERO_WEIGHT in the Khronos validator.
    joints[weights == 0] = 0
    prim["attributes"]["JOINTS_0"] = add(joints, "VEC4", 5121)
    prim["attributes"]["WEIGHTS_0"] = add(weights, "VEC4")
    doc["nodes"][0]["skin"] = 0

    names, parents, pivots = skeleton(m)
    absolute = pivots * height + origin
    for i, name in enumerate(names):
        parent = parents[i]
        doc["nodes"].append(
            dict(name=name, translation=(absolute[i] - (absolute[parent] if i else 0)).tolist())
        )
        if i:
            doc["nodes"][1 + parent].setdefault("children", []).append(i + 1)
    doc["scenes"][doc.get("scene", 0)]["nodes"].append(1)
    inv = np.tile(np.eye(4, dtype="<f4"), (len(names), 1, 1))
    inv[:, 3, :3] = -absolute
    doc["skins"] = [
        dict(joints=list(range(1, len(names) + 1)), skeleton=1, inverseBindMatrices=add(inv, "MAT4"))
    ]

    times = np.arange(121, dtype="<f4") / 24
    t = times.astype(float)

    def phase(start, duration):
        return ramp((t - start) / duration)

    walk = phase(0, 0.24) - phase(1.76, 0.24)
    swing = np.sin(2 * np.pi * t) * walk
    squat = phase(2, 0.68) - phase(2.90, 0.68)
    lift = phase(3.58, 0.55) - phase(4.4, 0.60)
    nod = phase(3.6, 0.28) - phase(3.88, 0.32)
    attached = 0.0 if m.get("armor") else ramp((0.29 - m["wrist_width"] / m["neck"]) / 0.08)
    if m.get("armor"):
        # Smaller joint travel for the armor profile. Retain the full gait.
        squat *= 0.79
        lift *= 0.84
    clearance = m.get("clearance_angle", 0.0) * (phase(0, 0.16) - phase(4.84, 0.16))
    rotations = {
        1: (-17 * squat, 3 * swing, 0),
        2: (-9 * squat, 0, 0),
        3: (8 * squat, 0, 0),
        4: (13 * squat - 7 * nod - 3 * attached * walk, -8 * lift, 0),
    }
    if profile == "armor":
        for k in (3, 4):
            rotations[k] = tuple(angle * m["neck_travel"] for angle in rotations[k])
    legs = []
    for sign, start in ((-1, 5), (1, 12)):
        step = sign * swing * (1 - 0.28 * attached)
        bend = (1 - 0.20 * attached) * walk * np.maximum(0, sign * np.cos(2 * np.pi * t)) ** 2
        thigh = 15 * step + 14 * bend + 68 * squat
        calf = -30 * bend - 106 * squat
        rotations[start + 3] = (thigh, 0, 0)
        rotations[start + 4] = (calf, 0, 0)
        rotations[start + 5] = (-thigh - calf, 0, 0)
        rotations[start + 6] = (0, 0, 0)
        a = m["hip"] - m["knee"]
        b = m["knee"] - m["ankle"]
        legs.append(a * np.cos(np.radians(thigh)) + b * np.cos(np.radians(thigh + calf)))
        reach = lift if sign < 0 else lift * 0.10
        rotations[start] = (
            (-13 * step + 51 * squat + 24 * reach) * (1 - 0.12 * attached),
            0,
            sign * (17 * squat + 62 * reach) * (1 - 0.44 * attached)
            + sign * attached * (12 * walk + 6 * squat + 4 * lift)
            + sign * clearance * (1 - reach) * (1 - 0.5 * squat),
        )
        rotations[start + 1] = (
            7 * bend + 16 * squat + (15 + 68 * attached) * reach,
            0,
            sign * (32 + 2 * attached) * reach,
        )
        rotations[start + 2] = (-10 * reach, 0, sign * 12 * reach)
    xyz = np.tile(absolute[0], (len(t), 1))
    xyz[:, 1] += (np.maximum(*legs) - (a + b)) * height
    xyz[:, 2] += (a * np.sin(np.radians(68 * squat)) - b * np.sin(np.radians(38 * squat))) * height
    if profile == "armor":
        # Closed-form forward kinematics on the lowermost vertices. Include
        # the measured fore/aft offsets of both knee and ankle axes.
        soles = []
        for index, sign in ((8, -1), (15, 1)):
            foot = points[(v[:, 1] < 0.028) & (sign * v[:, 0] > 0)]
            if not len(foot):
                raise ValueError("Both feet must have a sole")
            q1 = Rotation.from_euler("x", rotations[index][0][:, None], degrees=True)
            q2 = q1 * Rotation.from_euler("x", rotations[index + 1][0][:, None], degrees=True)
            knee = absolute[index] + q1.apply(absolute[index + 1] - absolute[index])
            ankle = knee + q2.apply(absolute[index + 2] - absolute[index + 1])
            soles.append(foot[:, 1].min() + ankle[:, 1] - absolute[index + 2, 1])
        xyz[:, 1] += origin[1] - np.minimum(*soles) - (xyz[:, 1] - absolute[0, 1])
    clip = dict(name="Walk_Squat_Raise", channels=[], samplers=[])
    timeline = add(times, "SCALAR")
    # For tight stances first move the upper arms laterally to clear the coat.
    if attached > 0:
        amount = phase(0, 0.16) - phase(4.84, 0.16)
        for sign, index in ((-1, 5), (1, 12)):
            offset = np.tile(absolute[index] - absolute[parents[index]], (len(t), 1))
            offset[:, 0] += sign * attached * 0.023 * amount * height
            clip["channels"].append(
                dict(sampler=len(clip["samplers"]), target=dict(node=index + 1, path="translation"))
            )
            clip["samplers"].append(
                dict(input=timeline, output=add(offset.astype("<f4"), "VEC3"), interpolation="LINEAR")
            )
    clip["channels"].append(dict(sampler=len(clip["samplers"]), target=dict(node=1, path="translation")))
    clip["samplers"].append(
        dict(input=timeline, output=add(xyz.astype("<f4"), "VEC3"), interpolation="LINEAR")
    )
    for i, angles in rotations.items():
        quat = Rotation.from_euler(
            "xyz", np.column_stack(np.broadcast_arrays(*angles, t)[:3]), degrees=True
        ).as_quat()
        clip["channels"].append(
            dict(sampler=len(clip["samplers"]), target=dict(node=i + 1, path="rotation"))
        )
        clip["samplers"].append(
            dict(input=timeline, output=add(quat.astype("<f4"), "VEC4"), interpolation="LINEAR")
        )
    doc["animations"] = [clip]
    doc["buffers"][0]["byteLength"] = len(buf)
    meta = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    meta += b" " * (-len(meta) % 4)
    with dest.open("xb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(buf), len(meta), b"JSON"))
        f.write(meta)
        f.write(struct.pack("<I4s", len(buf), b"BIN\0"))
        f.write(buf)
    saved, binary = load(dest)
    original, _ = load(src)
    if binary[: len(raw)] != raw:
        raise ValueError("Original streams changed")
    for key in ("materials", "textures", "images", "samplers"):
        if original.get(key) != saved.get(key):
            raise ValueError("Material changed")
    if not np.allclose(weights.sum(1), 1) or weights.min() < 0:
        raise ValueError("Invalid weights")

    # Compare the actual referenced attributes after remapping, not just the preserved prefix.
    rendered = saved["meshes"][0]["primitives"][0]
    new_faces = read(saved, binary, rendered["indices"]).reshape(-1, 3)
    for key, index in original["meshes"][0]["primitives"][0]["attributes"].items():
        old = read(original, raw, index)
        new = read(saved, binary, rendered["attributes"][key])
        if not np.array_equal(old[faces], new[new_faces[: len(faces)]]):
            raise ValueError("Triangle corner data changed: " + key)
    if not np.isfinite(weights).all():
        raise ValueError("Invalid weights")
    # Independently verify topology including skin discontinuities.
    boundaries = topology(
        read(saved, binary, rendered["attributes"]["POSITION"]), new_faces, joints, weights
    )
    return dict(
        mode=profile,
        topology=boundaries,
        input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        profile=m,
        vertices=len(joints),
        seam_duplicates=seams,
        triangles=len(new_faces),
        original_triangles=len(faces),
        added_triangles=patches,
        loops=loops,
        preserved_bytes=len(raw),
        bones=len(names),
        materials_unchanged=True,
        visual_approval="pending",
    )


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2))
