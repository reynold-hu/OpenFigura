"""Render the actual generated GLB with fixed views and preserve an editable Blend."""

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from orbital_strain import relax

OUT = Path(sys.argv[-1])
SOURCE = Path(sys.argv[-2])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.context.scene.render.fps = 24
bpy.ops.import_scene.gltf(filepath=str(SOURCE))
out = Path(sys.argv[-1])
scene = bpy.context.scene
scene.frame_set(0)
(obj,) = [o for o in scene.objects if o.type == "MESH" and o.find_armature()]
mesh = obj.data
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
orig = list(bm.verts)
records = []
for side in "LR":
    with np.load(out / (side + ".npz")) as src:
        cfg = dict(src)
        records.append(cfg)
        for i in cfg["restore"]:
            orig[i].co.y = cfg["depth"][i]
        cfg["old"] = [bm.faces[int(i)] for i in cfg["remove"]]
        cfg["border"] = [orig[i] for i in cfg["rim"]]
        cfg["coords"] = [tuple(v.co) for v in cfg["border"]]
        cfg["inner"] = [[tuple(orig[i].co) for i in pair] for pair in cfg["inside"]]

for cfg in records:
    bmesh.ops.delete(bm, geom=cfg["old"], context="FACES")
    verts = [
        orig[i] for i in np.union1d(cfg["merge"], cfg["hidden"]) if orig[i].is_valid
    ]
    deform_layer = bm.verts.layers.deform.active
    targets = {}
    for v in verts:
        ident = tuple(v.co)
        if ident in targets and dict(v[deform_layer].items()) != dict(
            targets[ident][deform_layer].items()
        ):
            raise ValueError("Conflicting skin weights at socket weld")
        targets[ident] = v
    cfg["surrounding"] = list(targets.values())
    bmesh.ops.weld_verts(
        bm,
        targetmap={v: targets[tuple(v.co)] for v in verts if v != targets[tuple(v.co)]},
    )
    cfg["ring"] = [targets[tuple(co)] for co in cfg["coords"]]
    cfg["inner_edges"] = [
        (targets[a], targets[b])
        for a, b in cfg["inner"]
        if a in targets and b in targets
    ]
    if len(cfg["inner_edges"]) != len(cfg["inner"]):
        raise ValueError("Interior weld failed")
mat = bpy.data.materials.new("Rebuilt lid skin")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes["Principled BSDF"]
c = nodes.new("ShaderNodeVertexColor")
c.layer_name = "Orbit"
mat.node_tree.links.new(c.outputs[0], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.76
mesh.materials.append(mat)
deform = bm.verts.layers.deform.verify()
tint = bm.loops.layers.float_color.new("Orbit")


def untangle(cfg):
    """Relax only triangles involved in nonadjacent intersections near the socket.

    The margin, welded rim, and sphere are fixed. Search locally and keep
    only improvements. A remaining hit must still fail the independent audit.
    """
    center = Vector(cfg["centre"])
    radius = float(cfg["radius"])
    fixed = set(cfg["ring"] + cfg["verts"])
    base = {
        v
        for v in cfg["surrounding"]
        if v.is_valid and (v.co - center).length < radius * 2.45
    }
    region = list({f for v in base | fixed | set(cfg["caps"]) for f in v.link_faces})
    points = list({v for f in region for v in f.verts})
    idx = {v: i for i, v in enumerate(points)}
    tri = [tuple(idx[v] for v in f.verts) for f in region]

    def intersections():
        tree = BVHTree.FromPolygons([v.co for v in points], tri, all_triangles=True)
        return [
            (i, j)
            for i, j in tree.overlap(tree)
            if i < j and not set(tri[i]).intersection(tri[j])
        ]

    hits = intersections()
    start = len(hits)
    for _ in range(18):
        if not hits:
            break
        active = {
            v for pair in hits for i in pair for v in region[i].verts if v not in fixed
        }
        origin = {v: v.co.copy() for v in active}
        best = origin
        before = len(hits)
        for level in (1, 2):
            for factor in (0.45, 0.82):
                for v, co in origin.items():
                    v.co = co
                for _pass in range(level):
                    dest = {}
                    for v in active:
                        mean = sum(
                            (e.other_vert(v).co for e in v.link_edges), v.co * 0
                        ) / len(v.link_edges)
                        q = v.co.lerp(mean, factor)
                        if (q - center).length < radius * 1.035:
                            q = center + (q - center).normalized() * radius * 1.035
                        dest[v] = q
                    for v, q in dest.items():
                        v.co = q
                trial = intersections()
                if len(trial) < len(hits):
                    hits = trial
                    best = dest
                if not hits:
                    break
            if not hits:
                break
        for v, co in best.items():
            v.co = co
        if len(hits) == before:
            break
    print("untangle", start, len(hits), flush=True)


def test_cap(loop, faces):
    base = list({f for v in loop for f in v.link_faces if f.material_index == 0})

    def tree(fs):
        pts = list({v for f in fs for v in f.verts})
        idx = {v: i for i, v in enumerate(pts)}
        return BVHTree.FromPolygons(
            [v.co for v in pts],
            [[idx[v] for v in f.verts] for f in fs],
            all_triangles=True,
        )

    a = tree(base)
    b = tree(faces)
    hits = [
        (i, j)
        for i, j in a.overlap(b)
        if not set(base[i].verts).intersection(faces[j].verts)
    ]
    return hits, base


for side, cfg in zip("LR", records, strict=True):
    verts = []
    for co in cfg["co"][0]:
        v = bm.verts.new(co)
        v[deform][obj.vertex_groups["Head"].index] = 1.0
        verts.append(v)
    cfg["verts"] = verts
    allv = verts + cfg["ring"]
    lookup = {v: i for i, v in enumerate(allv)}
    for tri in cfg["faces"]:
        f = bm.faces.new([allv[i] for i in tri])
        f.material_index = len(mesh.materials) - 1
        f.smooth = True
        for l in f.loops:
            l[tint] = [*cfg["colors"][lookup[l.vert]], 1.0]
    shell = set(cfg["ring"])
    zone = set(shell)
    weights = dict.fromkeys(zone, 1.0)
    for depth in range(6):
        zone.update(
            [
                e.other_vert(v)
                for v in zone
                for e in v.link_edges
                if e.other_vert(v) not in lookup
            ]
        )
        for v in zone:
            weights.setdefault(v, 0.5 + 0.5 * np.cos(np.pi * (depth + 1) / 6))
    cfg["zone"] = list(zone)
    cfg["influence"] = [weights[v] for v in cfg["zone"]]
    wing = bool(cfg["wing"])
    for _ in range(21 if wing else 11):
        dest = {}
        for v in zone:
            if not v.is_manifold or weights[v] < 0.5:
                continue
            avg = sum((e.other_vert(v).co for e in v.link_edges), v.co * 0) / len(
                v.link_edges
            )
            dest[v] = v.co.lerp(avg, 0.52 if v in shell else (0.32 if wing else 0.19))
        for v, co in dest.items():
            v.co = co
    # Displace the local skin along the ray away from the original sphere,
    # blending to zero over the next few rings. Never transform the eyeball.
    center = Vector(cfg["centre"])
    radius = float(cfg["radius"])
    # Strictly increasing in the radius. Preserve layer order, including
    # both sides of thin hair that touches the orbit.
    neighborhood = [v for v in cfg["surrounding"] if v.is_valid]
    inner = min((v.co - center).length / radius for v in neighborhood)
    if inner < 1.035:
        limit = 1.30
        gain = (limit - 1.045) / (limit - inner)
        for v in neighborhood:
            ray = v.co - center
            radial = ray.length / radius
            if radial < limit:
                v.co = center + ray.normalized() * radius * (
                    limit - (limit - radial) * gain
                )
    cfg["caps"] = []
    # Close each excised buried sheet behind its globe.
    links = dict(cfg["inner_edges"])
    while links:
        first = next(iter(links))
        loop = [first]
        while True:
            nxt = links.pop(loop[-1])
            if nxt == first:
                break
            loop.append(nxt)
        width = float(cfg["width"])
        radius = max(v.co.length for v in scene.objects["Eye." + side].data.vertices)
        center = Vector(cfg["centre"])
        rel = np.asarray([v.co - center for v in loop])
        norm = rel / np.linalg.norm(rel, axis=1)[:, None]
        angle = np.arctan2(norm[:, 2], norm[:, 0])
        step = np.angle(np.exp(1j * (np.roll(angle, -1) - angle)))
        main = abs(step.sum()) > 3
        if main:
            axis = np.array([0.0, -1.0, 0.0])

        cap = []
        boundary = list(loop)

        def fill(vv, cap=cap):
            f = bm.faces.new(vv)
            cap.append(f)
            f.material_index = len(mesh.materials) - 1
            for l in f.loops:
                l[tint] = [0.25, 0.14, 0.11, 1.0]

        def add(d, center=center, radius=radius, width=width, cfg=cfg):
            q = bm.verts.new(center + Vector(d) * (radius + 0.115 * width))
            q[deform][obj.vertex_groups["Head"].index] = 1.0
            cfg["caps"].append(q)
            return q

        # project a regularized ring onto the inside of the cavity
        if not main:
            sides = [bm.edges.get((loop[i - 1], v)) for i, v in enumerate(loop)]
            sealed = bmesh.ops.triangle_fill(
                bm, edges=sides, use_beauty=True, use_dissolve=False
            )
            for f in sealed["geom"]:
                if isinstance(f, bmesh.types.BMFace):
                    f.material_index = len(mesh.materials) - 1
                    for l in f.loops:
                        l[tint] = [0.25, 0.14, 0.11, 1.0]
            continue
        theta = np.arccos(np.clip(norm @ axis, -1, 1))
        phase = (
            np.r_[0.0, np.cumsum(np.maximum(0.015, step[:-1]))]
            * 2
            * np.pi
            / np.maximum(0.015, step).sum()
            + angle[0]
        )
        phase += np.angle(np.mean(np.exp(1j * (angle - phase))))
        basis = np.column_stack((np.cos(phase), np.zeros(len(loop)), np.sin(phase)))
        for _ in range(1):
            theta = (np.roll(theta, 1) + np.roll(theta, -1) + 2 * theta) / 4
        # Regularize the inner boundary before bridging to the sphere.

        steps = 12
        for _ in range(2 if not wing else 1):
            coords = [v.co.copy() for v in loop]
            for i, v in enumerate(loop):
                v.co = v.co.lerp(
                    (coords[i - 1] + coords[(i + 1) % len(loop)]) * 0.5, 0.53
                )
        for level in range(steps):
            arc = theta[:, None] * (1 - level / steps)
            dirs = np.sin(arc) * basis + np.cos(arc) * axis
            back = [add(d) for d in dirs]
            for i, v in enumerate(loop):
                fill((loop[i - 1], v, back[i]))
                fill((loop[i - 1], back[i], back[i - 1]))
            loop = back
        pivot = add(axis)
        for i, v in enumerate(loop):
            fill((loop[i - 1], v, pivot))
        hits, base = test_cap(boundary, cap)
        if hits:
            # Move only the contact neighborhood along candidate axes.
            ring1 = {v for f in cap for v in f.verts if v not in boundary}
            affected = {v for i, j in hits for v in cap[j].verts if v in ring1}
            affected.update(v for i, j in hits for v in cap[j].verts if v in boundary)
            affected = list(affected)
            origin = [v.co.copy() for v in affected]
            success = False
            for strength in (0.035, 0.08, 0.14, 0.22):
                for sign in (-1.0, 1.0):
                    for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
                        for v, ref in zip(affected, origin):
                            v.co = ref + Vector(axis) * (strength * sign * width)
                        if not test_cap(boundary, cap)[0]:
                            success = True
                            break
                    if success:
                        break
                if success:
                    break
            print("repair", success, strength)
            if not success:
                raise ValueError("Unresolved cavity intersection")
    untangle(cfg)
    relax(
        cfg["co"],
        cfg["faces"],
        int(cfg["m"]),
        np.array([v.co for v in cfg["ring"]]),
        cap=1.75,
    )
    bad = sum(not v.is_manifold for v in cfg["ring"])
    if bad or any(not edge.is_contiguous for v in cfg["ring"] for edge in v.link_edges):
        raise ValueError("Non-manifold eyelid join")
    print(
        side,
        "rim",
        len(cfg["ring"]),
        "nonmanifold",
        bad,
        "noncontig",
        sum(
            not e.is_contiguous
            for v in cfg["ring"]
            for e in v.link_edges
            if e.is_manifold
        ),
        flush=True,
    )
bm.verts.index_update()
for cfg in records:
    cfg["blended"] = [v.index for v in cfg["zone"]]
    cfg["indices"] = [v.index for v in cfg["verts"]]
    cfg["outer"] = [v.index for v in cfg["ring"]]
bm.to_mesh(mesh)
bm.free()
mesh.update()
# The GLB carries split normals on removed relief. Replace the perimeter
# loops with a smooth head-space fit, retaining all unrelated normals.
normal = np.empty((len(mesh.loops), 3), "f")
mesh.corner_normals.foreach_get("vector", normal.ravel())
verts = np.empty((len(mesh.vertices), 3), "f")
mesh.vertices.foreach_get("co", verts.ravel())
idx = np.empty(len(mesh.loops), "i")
mesh.loops.foreach_get("vertex_index", idx)
for cfg in records:
    mask = np.isin(idx, cfg["blended"] + cfg["indices"])
    xyz = (verts[idx[mask]] - cfg["centre"]) / float(cfg["width"])
    sign = np.sign(cfg["centre"][0])
    target = np.column_stack(
        (0.38 * xyz[:, 0] + 0.17 * sign, np.ones(len(xyz)), 0.23 * xyz[:, 2])
    )
    target /= np.linalg.norm(target, axis=1, keepdims=True)
    influence = np.isin(idx[mask], cfg["indices"] + cfg["outer"]).astype(float)
    lateral = xyz[:, 0] * sign
    if bool(cfg["wing"]):
        influence = np.maximum(
            influence,
            np.clip((lateral - 1.22) / 0.44, 0, 1)
            * np.clip((1.19 - abs(xyz[:, 2])) / 0.55, 0, 1),
        )
    blend = np.zeros(len(mesh.vertices))
    blend[cfg["blended"]] = cfg["influence"]
    influence = np.maximum(influence, blend[idx[mask]])
    mixed = normal[mask] * (1 - influence[:, None]) + target * influence[:, None]
    normal[mask] = mixed / np.maximum(
        np.linalg.norm(mixed, axis=1, keepdims=True), 1e-8
    )
mesh.normals_split_custom_set(normal)
obj.shape_key_add(name="Basis", from_mix=False)
for i, name in enumerate(["HalfBlink", "Blink"], 1):
    key = obj.shape_key_add(name=name, from_mix=False)
    for side, cfg in zip("LR", records, strict=True):
        for j, co in zip(cfg["indices"], cfg["co"][i]):
            key.data[j].co = co
    for frame in [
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
    ]:
        phase = next((frame - a for a in (23, 63, 98) if a - 2 <= frame <= a + 6), None)
        key.value = float(phase in ((-1, 4) if i == 1 else (0, 2)))
        key.keyframe_insert("value", frame=frame)
for fc in (
    mesh.shape_keys.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
):
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"
for side, cfg in zip("LR", records, strict=True):
    eye = scene.objects["Eye." + side]
    if (
        not np.allclose(eye.scale, 1.0)
        or abs(float(cfg["radius"]) - max(v.co.length for v in eye.data.vertices))
        > 1e-6
    ):
        raise ValueError("Globe must retain source radius")
    for pre in ["UpperLid.", "LowerLid."]:
        bpy.data.objects.remove(scene.objects[pre + side], do_unlink=True)
    m = int(cfg["m"])
    for suffix, ids in [
        ("Rim", cfg["outer"]),
        ("Patch", cfg["indices"]),
        ("Margin", cfg["indices"][: 2 * m]),
    ]:
        obj.vertex_groups.new(name=suffix + "." + side).add(ids, 1.0, "REPLACE")
    (out / (side + ".json")).write_text(
        json.dumps(
            {
                "m": m,
                "indices": cfg["indices"],
                "outer": cfg["outer"],
                "source_radius": float(cfg["radius"]),
                "globe_radius": max(v.co.length for v in eye.data.vertices),
                "detail_vertices": int(np.count_nonzero(cfg["detail"] > 0.01)),
            }
        )
    )
scene.frame_set(0)
bpy.context.view_layer.update()

meshes = [
    o
    for o in bpy.context.scene.objects
    if o.type == "MESH" and not o.hide_render and o.name != "Icosphere"
]
assert meshes, "Generated GLB has no meshes"
bpy.context.view_layer.update()
points = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector(tuple(min(v[i] for v in points) for i in range(3)))
hi = Vector(tuple(max(v[i] for v in points) for i in range(3)))
height = hi.z - lo.z
assert height > 0
parent = bpy.data.objects.new("Presentation normalization", None)
bpy.context.collection.objects.link(parent)
for obj in list(bpy.context.scene.objects):
    if obj != parent and obj.parent is None and obj.name != "Icosphere":
        obj.parent = parent
parent.scale = (1 / height,) * 3
parent.location = (
    -(hi.x + lo.x) / 2 / height,
    -(hi.y + lo.y) / 2 / height,
    -lo.z / height,
)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 5
scene.cycles.use_denoising = True
scene.render.resolution_x = 768
scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
world = bpy.data.worlds.new("Neutral studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.5
for loc, energy, size in [
    ((-2, -3, 4), 180, 4),
    ((2, -1, 2), 90, 3),
    ((0, 2, 3), 120, 3),
]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    o = bpy.context.object
    o.data.energy = energy
    o.data.size = size
    o.rotation_euler = (
        (Vector((0, 0, 0.5)) - o.location).to_track_quat("-Z", "Y").to_euler()
    )
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.002))
floor = bpy.context.object
floor.name = "Review floor"
bpy.ops.object.camera_add(location=(0, -4, 0.5))
camera = bpy.context.object
scene.camera = camera
camera.data.type = "ORTHO"
camera.data.sensor_fit = "HORIZONTAL"
camera.data.ortho_scale = 0.9

scene.frame_start = 0
scene.frame_end = 119
scene.frame_set(0)
camera.location = (0, 4, 0.5)
camera.rotation_euler = (
    (Vector((0, 0, 0.5)) - camera.location).to_track_quat("-Z", "Y").to_euler()
)
camera.data.ortho_scale = 0.9
scene.render.resolution_x = 480
scene.render.resolution_y = 640
animated = any(o.type == "ARMATURE" for o in scene.objects)
scene.render.filepath = str(OUT / ("rest.png" if animated else "static.png"))
if animated:
    scene.render.filepath = "//preview/"
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "motion.blend"), copy=True)
