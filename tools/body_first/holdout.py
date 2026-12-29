"""Three holdout motions with stationary lead and tail frames."""
import bpy, sys, math
from mathutils import Quaternion
from math import radians, sin, pi
from pathlib import Path
rig, = [o for o in bpy.context.scene.objects if o.type=='ARMATURE']
rig.animation_data_clear()
for b in rig.pose.bones:
    b.matrix_basis.identity()
def turn(name,x=0,y=0,z=0):
    b=rig.pose.bones[name]
    r=b.bone.matrix_local.to_quaternion()
    b.rotation_mode='QUATERNION'
    b.rotation_quaternion=r.inverted() @ Quaternion((0,0,1),radians(z)) @ Quaternion((1,0,0),radians(x)) @ Quaternion((0,1,0),radians(y)) @ r
    b.keyframe_insert('rotation_quaternion',frame=f)
for f in range(1,97):
    pulse=sin(pi*max(0,min(1,((f-1)%32-4)/23)))**2
    lean=pulse if f<=32 else 0
    reach=pulse if 32<f<=64 else 0
    curl=pulse if f>64 else 0
    turn('spine_01',8*reach,17*lean)
    turn('spine_03',4*reach,12*lean)
    turn('head',-8*reach,-15*lean)
    for side,k in [('_l',1),('_r',-1)]:
        bone=rig.data.bones['upperarm'+side]
        axis=bone.tail_local-bone.head_local
        rest=math.degrees(math.atan2(abs(axis.x),-axis.z))
        turn('upperarm'+side,-83*reach+12*k*curl,k*(rest-25-42*lean-18*curl))
        turn('lowerarm'+side,-8-22*lean+8*reach)
    turn('thigh_r',18*curl,15*curl)
    turn('calf_r',58*curl)
    turn('foot_r',-23*curl)
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[-1])/'candidate.blend'),copy=True)
