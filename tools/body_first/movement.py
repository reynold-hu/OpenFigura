"""Exercise the same new motion on each rig before dressing."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Quaternion
from math import radians, sin, pi

rig, = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
rig.animation_data_clear()
for b in rig.pose.bones:
    b.matrix_basis.identity()


def rotate(name, x=0, y=0, z=0):
    b = rig.pose.bones[name]
    r = b.bone.matrix_local.to_quaternion()
    b.rotation_mode = 'QUATERNION'
    b.rotation_quaternion = (r.inverted() @ Quaternion((0,0,1), radians(z))
                             @ Quaternion((1,0,0), radians(x))
                             @ Quaternion((0,1,0), radians(y)) @ r)
    b.keyframe_insert('rotation_quaternion', frame=f)


for f in range(1,97):
    t = (f-1) % 32 / 31
    pulse = sin(pi*t)**2
    turn = 48*sin(2*pi*t)*sin(pi*t) if f <= 32 else 0
    bow = pulse if 32 < f <= 64 else 0
    kick = pulse if f > 64 else 0
    rotate('spine_01', 30*bow-8*kick, 0, turn*.52)
    rotate('spine_03', 13*bow, 0, turn*.48)
    rotate('head', -16*bow, 0, -turn*.45)
    for side,k in [('_l',1),('_r',-1)]:
        bone = rig.data.bones['upperarm'+side]
        axis = bone.tail_local - bone.head_local
        rest = math.degrees(math.atan2(abs(axis.x), -axis.z))
        rotate('upperarm'+side, -32*bow+24*k*kick, k*(rest-22-abs(turn)*.55-14*kick))
        rotate('lowerarm'+side, -15-24*bow-15*kick)
    rotate('thigh_l', -70*kick, -8*kick)
    rotate('calf_l', 42*kick)
    rotate('foot_l', 24*kick)
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[-1])/'candidate.blend'),copy=True)
