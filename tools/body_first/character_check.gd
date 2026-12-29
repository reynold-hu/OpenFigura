extends SceneTree
func _initialize():
    review.call_deferred()
func review():
    var gltf = GLTFDocument.new()
    var state = GLTFState.new()
    if gltf.append_from_file(OS.get_cmdline_user_args()[0],state)!=OK:
        quit(1)
        return
    var model = gltf.generate_scene(state)
    root.add_child(model)
    var sk = model.find_children("*","Skeleton3D",true,false)[0]
    var player = model.find_children("*","AnimationPlayer",true,false)[0]
    var name = player.get_animation_list()[0]
    var index = sk.find_bone("Forearm.L")
    var head = sk.find_bone("Head")
    var eyes = model.find_children("Eye*","MeshInstance3D",true,false)
    var lids = model.find_children("*Lid*","MeshInstance3D",true,false)
    for node in model.find_children("*","MeshInstance3D",true,false):
        print(node.name, " shapes ",node.get_blend_shape_count())
    print(name, " duration ",player.get_animation(name).length," bones ",sk.get_bone_count())
    if index<0 or head<0 or sk.get_bone_count()!=19 or eyes.size()!=2 or lids.size()!=4:
        quit(1)
        return
    player.play(name)
    player.speed_scale=0
    var start
    var peak=0.
    var error=0.
    var open
    var gaze=0.
    var closed=0
    for i in range(121):
        player.seek(i/24.,true)
        var p=sk.get_bone_global_pose(index).origin
        if i==0:
            start=p
            open=eyes[0].quaternion
        error=start.distance_to(p)
        peak=max(peak,error)
        gaze=max(gaze,eyes[0].quaternion.angle_to(open))
        var all_closed=true
        for lid in lids:
            var k=lid.find_blend_shape_by_name("Blink")
            if k<0 or lid.get_blend_shape_value(k)<.99: all_closed=false
        if all_closed:closed+=1
    print("Elbow travel ",peak," loop error ",error," gaze radians ",gaze," blink frames ",closed)
    quit(0 if peak>.04 and error<.0001 and gaze>.07 and closed>0 else 1)
