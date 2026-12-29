"""Independent Blender QA. All arm/trunk surface crossings, including shoulders."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
mesh, = [o for o in scene.objects if o.type == 'MESH' and o.find_armature()]
mesh.data.calc_loop_triangles()
triangles = np.empty(3*len(mesh.data.loop_triangles), np.int32)
mesh.data.loop_triangles.foreach_get("vertices", triangles)
triangles = triangles.reshape(-1,3)
regions = np.array([a.value for a in mesh.data.attributes["repair_region"].data])
groups = regions[triangles]
mixed = int((groups.max(axis=1)!=groups.min(axis=1)).sum())
# Include every triangle, including the joint transitions. Exclude only
# topological neighbors that literally share a vertex (not a clearance test).
face_regions = np.where(groups[:,1]==groups[:,2],groups[:,1],groups[:,0])
parts = []
faces = []
for region in np.unique(regions):
    selected = triangles[face_regions==region]
    faces.append(selected)
    ids, indices = np.unique(selected, return_inverse=True)
    parts.append((ids,indices.reshape(-1,3).tolist()))
if len(parts)!=3:
    raise ValueError("Expected trunk and two arm regions")
stats = {}
for frame in range(scene.frame_start,scene.frame_end+1):
    scene.frame_set(frame)
    evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    points = np.empty(3*len(regions),np.float32)
    evaluated.vertices.foreach_get("co",points)
    trees = [BVHTree.FromPolygons(points.reshape(-1,3)[ids].tolist(),faces,all_triangles=True)
             for ids,faces in parts]
    stats[frame] = []
    for i,j in ((0,1),(0,2),(1,2)):
        pairs = trees[i].overlap(trees[j])
        if mixed and pairs:
            rows,cols = np.asarray(pairs).T
            shared = (faces[i][rows,:,None] == faces[j][cols,None,:]).any(axis=(1,2))
            stats[frame].append(int((~shared).sum()))
        else:
            stats[frame].append(len(pairs))
with Path(sys.argv[-1]).open("x") as out:
    json.dump(dict(scope=["trunk_left","trunk_right","left_right"],mixed=mixed,frames=stats),out)
print("Frames with arm intersections",sum(any(row) for row in stats.values()))
