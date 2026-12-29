extends SceneTree

func _initialize():
    run.call_deferred()

func run():
    var doc = GLTFDocument.new()
    var state = GLTFState.new()
    if doc.append_from_file(OS.get_cmdline_user_args()[0], state) != OK:
        quit(1)
        return
    var model = doc.generate_scene(state)
    root.add_child(model)
    var player = model.find_children("*", "AnimationPlayer", true, false)[0]
    if player.get_animation_list().size() != 1:
        quit(1)
        return
    player.play(player.get_animation_list()[0])
    var garments = model.find_children("*", "MeshInstance3D", true, false).filter(
        func(o): return o.get_blend_shape_count() > 0)
    if garments.is_empty():
        quit(1)
        return
    for f in range(1, 97):
        player.seek(f / 24.0, true)
        for o in garments:
            var total = 0.0
            for j in o.get_blend_shape_count():
                var w = o.get_blend_shape_value(j)
                total += w
                if w > 0.001 and abs(int(o.mesh.get_blend_shape_name(j).get_slice("_", 1)) - f) >= 4:
                    print("mistimed ", f, o.name, j, w)
                    quit(1)
                    return
            if not is_finite(total) or abs(total - 1.0) > 0.001:
                print("invalid ", f, o.name, total)
                quit(1)
                return
    print("checked 96 frames, garments ", garments.size())
    quit(0)
