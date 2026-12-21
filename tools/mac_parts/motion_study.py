"""Substitute only the benchmark parts on the existing P3 rig, without cleanup."""
from pathlib import Path
import bpy,sys,json
import numpy as np
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
r=Path(sys.argv[-2])
case=sys.argv[-1]
orig=next(o for o in s.objects if o.type=='MESH' and not o.name.startswith('P3-') and o.find_armature())
names=[g.name for g in orig.vertex_groups]
parts={int(o.name[3:]):o for o in s.objects if o.name.startswith('P3-')}
rig=orig.find_armature()
folder=r/case
s.display.shading.color_type='MATERIAL'
for key in (sys.argv[-3],) if sys.argv[-3]=='smooth' else ('raw-12-64','visible-12-64','visible-12-128'):
    items=parts.copy()
    changed=set()
    for i,source in parts.items():
        path=r/f'{case}-{i}'/f'bound-{key}.npz'
        if not path.exists():continue
        z=np.load(path)
        data=bpy.data.meshes.new(f'{key}-{i}')
        data.from_pydata(z['v'].tolist(),[],z['f'].tolist())
        data.materials.append(source.data.materials[0])
        data.polygons.foreach_set('use_smooth',np.ones(len(z['f']),bool))
        data.update()
        o=bpy.data.objects.new(data.name,data)
        s.collection.objects.link(o)
        o.parent=rig
        o.modifiers.new('Rig','ARMATURE').object=rig
        assert len(names)==z['w'].shape[1]
        for name,col in zip(names,z['w'].T):
            ids=np.flatnonzero(col)
            if not len(ids):continue
            g=o.vertex_groups.new(name=name)
            for j in ids:g.add([int(j)],float(col[j]),'REPLACE')
        items[i]=o
        changed.add(i)
    if not changed:raise ValueError('no candidates')
    for o in s.objects:
        if o.type=='MESH':
            o.hide_render=o not in items.values()
            o.hide_set(o.hide_render)
    s.frame_set(1)
    if key in ('visible-12-128','smooth'):
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/('smooth.blend' if key=='smooth' else 'diagnostic.blend')),copy=True)
    stats={}
    for frame in range(1,18):
        s.frame_set(frame)
        s.render.filepath=str(folder/f'{key}-{frame:02}.png')
        bpy.ops.render.render(write_still=True)
        graph=bpy.context.evaluated_depsgraph_get()
        trees={i:BVHTree.FromObject(o,graph) for i,o in items.items()}
        stats[frame]={f'{i}-{j}':len(trees[i].overlap(trees[j])) for i in changed for j in items if j not in changed or i<j}
        del trees
    (folder/f'{key}.json').write_text(json.dumps(stats,indent=2))
