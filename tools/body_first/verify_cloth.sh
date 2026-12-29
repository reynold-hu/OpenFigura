set -eu
for n in young senior; do
 dir="$D/$n/dynamic"
 mkdir -p "$dir/game"
 echo 'config_version=5' >"$dir/game/project.godot"
 api=cli
 if [ "$n" = senior ];then api=mcp;fi
 root=$("$PY" -c "import json;print(json.load(open('$D/$api.json'))['directory'])")
 cp "$D/tasks/$n/$root/candidate.blend" "$dir/"
 cp "$D/new/$n/dynamic/settle.json" "$dir/"
 run_blender(){
   blender -b --factory-startup --disable-autoexec "$dir/candidate.blend" -t 5 --python-exit-code 1 -P "$T/$1.py" -- "$2" >"$dir/$1.log" 2>&1
 }
 run_blender contact_audit "$dir/contacts.json"
 run_blender layer_audit "$dir/layers.json"
 run_blender hold_audit "$dir/hold.json"
 run_blender export_fit "$dir/game"
 "$PY" "$T/merge_fit.py" "$dir/game/split.glb" "$dir/game/base.glb"
 godot --headless --path "$dir/game" -s "$T/check_fit.gd" -- "$dir/game/base.glb" >"$dir/morph.log" 2>&1
 godot --path "$dir/game" --resolution 128x128 --quit-after 160 -s "$T/view_fit.gd" -- "$dir/game" >"$dir/view.log" 2>&1
 test -f "$dir/game/game-096.png"
done
PREVIOUS_DRAPE=$D/base HOLDOUT=1 "$PY" "$T/drape_review.py"
ffmpeg -v error -framerate 24 -i "$D/board-%03d.png" -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart "$D/comparison.mp4"
