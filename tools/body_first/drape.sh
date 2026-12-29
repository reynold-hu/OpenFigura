set -eu
if [ "$#" = 1 ];then set -- "$1" young senior;fi
for n in "${@:2}";do
 dir="$D/$n/$1"
 mkdir -p "$dir/game"
 echo 'config_version=5' >"$dir/game/project.godot"
 run_blender(){
   blender -b --factory-startup --disable-autoexec "$1" -t 5 --python-exit-code 1 -P "$T/$2.py" -- "$3" >"$dir/$2.log" 2>&1
 }
 if [ "$1" = raw ];then
   run_blender "$Q/$n/candidate.blend" movement "$dir"
 else
   run_blender "$D/$n/raw/candidate.blend" drape "$dir"
 fi
 run_blender "$dir/candidate.blend" contact_audit "$dir/contacts.json"
 run_blender "$dir/candidate.blend" layer_audit "$dir/layers.json"
 if [ "$1" = dynamic ];then
   run_blender "$dir/candidate.blend" export_fit "$dir/game"
   "$PY" "$T/merge_fit.py" "$dir/game/split.glb" "$dir/game/base.glb"
   godot --headless --path "$dir/game" -s "$T/check_fit.gd" -- "$dir/game/base.glb" >"$dir/morph.log" 2>&1
 else
   run_blender "$dir/candidate.blend" export_identity "$dir/game"
 fi
 godot --path "$dir/game" --resolution 128x128 --quit-after 160 -s "$T/view_fit.gd" -- "$dir/game" >"$dir/view.log" 2>&1
 test -f "$dir/game/game-096.png"
done
