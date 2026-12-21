set -eu
read x s b < "$B/paths"
for pair in bunny:$b xiaoman:$x;do
 n=${pair%%:*}
 env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "${pair#*:}" -t 5 --python-exit-code 1 -P "$T/render_caps.py" -- "$A/$n" >"$A/$n.log" 2>&1 || { tail "$A/$n.log"; exit 1; }
done
