extends SceneTree
func _initialize():
    render.call_deferred()
func render():
    var path=OS.get_cmdline_user_args()[0]
    var doc=GLTFDocument.new()
    var state=GLTFState.new()
    assert(doc.append_from_file(path+"/base.glb",state)==OK)
    var model=doc.generate_scene(state)
    var viewport=SubViewport.new()
    viewport.size=Vector2i(480,600)
    viewport.transparent_bg=true
    viewport.render_target_update_mode=SubViewport.UPDATE_ALWAYS
    root.add_child(viewport)
    viewport.add_child(model)
    var camera=Camera3D.new()
    viewport.add_child(camera)
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    camera.size=1.72
    camera.position=Vector3(1,.85,4)
    camera.look_at(Vector3(0,.72,0))
    camera.current=true
    var light=DirectionalLight3D.new()
    viewport.add_child(light)
    light.rotation_degrees=Vector3(-33,25,0)
    light.light_energy=1.35
    var player=model.find_children("*","AnimationPlayer",true,false)[0]
    player.play(player.get_animation_list()[0])
    player.speed_scale=0
    for f in range(96):
        player.seek((f+1)/24.0,true)
        await RenderingServer.frame_post_draw
        viewport.get_texture().get_image().save_png(path+"/game-%03d.png"%(f+1))
    quit()
