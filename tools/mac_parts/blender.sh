set -eu
read x s b < "$B/paths"
for pair in xiaoman:$x bunny:$b scifi:$s; do
 n=${pair%%:*}
 env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "${pair#*:}" -t 5 --python-exit-code 1 --python "$T/animate.py" -- "$D/dense/$n" >"$D/$n.$1.log" 2>&1 || tail "$D/$n.$1.log"
done
