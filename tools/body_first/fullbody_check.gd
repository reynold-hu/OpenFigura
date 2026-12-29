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
    print(name, " duration ",player.get_animation(name).length," bones ",sk.get_bone_count())
    if index<0 or head<0 or sk.get_bone_count()!=19:
        quit(1)
        return
    player.play(name)
    player.speed_scale=0
    var start
    var peak=0.
    var error=0.
    for i in range(121):
        player.seek(i/24.,true)
        var p=sk.get_bone_global_pose(index).origin
        if i==0:start=p
        error=start.distance_to(p)
        peak=max(peak,error)
    print("Elbow travel ",peak," loop error ",error)
    quit(0 if peak>.04 and error<.0001 else 1)
