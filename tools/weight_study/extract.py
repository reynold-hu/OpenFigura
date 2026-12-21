"""Blender background worker. Build an identical decimated donor for both transfers."""
import sys
from pathlib import Path
import bpy
import numpy as np

out = Path(sys.argv[-1])
out.mkdir(exist_ok=False)
obj, = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.find_armature()]
print("mesh", obj.name, obj.matrix_world, list(obj.data.attributes.keys()), flush=True)
for mod in obj.modifiers:
    mod.show_viewport = False
for name in ('target', 'source'):
    if name == 'source':
        dec = obj.modifiers.new('study', 'DECIMATE')
        dec.ratio = 0.10
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    mesh.calc_loop_triangles()
    v = np.empty((len(mesh.vertices), 3), np.float32)
    f = np.empty((len(mesh.loop_triangles), 3), np.int32)
    mesh.vertices.foreach_get('co', v.ravel())
    mesh.loop_triangles.foreach_get('vertices', f.ravel())
    w = np.zeros((len(v), len(obj.vertex_groups)), np.float32)
    for vertex in mesh.vertices:
        for g in vertex.groups:
            w[vertex.index, g.group] = g.weight
    np.savez(out / name, v=v, f=f, w=w)
    print(name, v.shape, f.shape, v.min(0), v.max(0), flush=True)
