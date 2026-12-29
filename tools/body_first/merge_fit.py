"""Pack synchronous scene channels into one glTF clip for AnimationPlayer."""
import json
import struct
from pathlib import Path
import sys


def combine(scene):
    clips = scene["animations"]
    rig, = [a for a in clips if any(c["target"]["path"] != "weights" for c in a["channels"])]
    targets = set()
    channels, samplers = [], []
    for clip in clips:
        for channel in clip["channels"]:
            target = channel["target"]
            key = target["node"], target["path"]
            if key in targets:
                raise ValueError(f"Conflicting animation tracks for {key}")
            targets.add(key)
            sampler = clip["samplers"][channel["sampler"]]
            if scene["accessors"][sampler["input"]]["count"] < 2:
                raise ValueError("Expected sampled animations")
            channels.append(dict(channel, sampler=len(samplers)))
            samplers.append(sampler)
    if not any(path == "weights" for _, path in targets):
        raise ValueError("Missing garment animation")
    scene["animations"] = [dict(name=rig["name"], channels=channels, samplers=samplers)]


def pack(source, output):
    data = source.read_bytes()
    magic, version, size, length, tag = struct.unpack_from("<4sIII4s", data)
    if (magic, version, size, tag) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Expected GLB 2")
    scene = json.loads(data[20:20+length])
    combine(scene)
    payload = json.dumps(scene, separators=(",", ":")).encode()
    payload += b" " * (-len(payload) % 4)
    header = struct.pack("<4sIII4s", magic, version, size-length+len(payload), len(payload), tag)
    output.write_bytes(header + payload + data[20+length:])


if __name__ == "__main__":
    pack(*map(Path, sys.argv[1:]))
