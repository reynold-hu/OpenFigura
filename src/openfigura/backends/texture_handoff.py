"""Apply a verified refine_texture result to a rig still using the source atlas."""
import hashlib
import json
import sys
from pathlib import Path


def atlas(doc, blob):
    material, = doc["materials"]
    texture = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    image = doc["images"][doc["textures"][texture]["source"]]
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    data = blob[start:start + view["byteLength"]]
    if not data or len(data) != view["byteLength"]:
        raise ValueError("Missing embedded atlas")
    return data


def handoff(root, output):
    import bpy
    from openfigura.core.glb_io import read_glb
    source = read_glb(root/"artifacts/model.glb")
    candidate = read_glb(root/"artifacts/model-refined.glb")
    digest = lambda b: hashlib.sha256(b).hexdigest()
    entries = json.loads((root/"provenance.json").read_text())["entries"]
    if not any(e.get("input_sha256")==digest(source[2]) and
               e.get("output_sha256")==digest(candidate[2]) and
               e.get("geometry_unchanged") and e.get("non_basecolor_buffers_identical")
               and e.get("status")=="pass" for e in entries):
        raise ValueError("No matching verified texture projection")
    old = atlas(*source[:2])
    data = atlas(*candidate[:2])
    img, = [i for i in bpy.data.images if i.packed_file and i.packed_file.data == old]
    if output.exists() or output.suffix != ".blend":
        raise ValueError("Expected new .blend output")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"base.png"
        path.write_bytes(data)
        replacement = bpy.data.images.load(str(path))
        if tuple(replacement.size)!=tuple(img.size):
            raise ValueError("Atlas dimensions changed")
        replacement.colorspace_settings.name = img.colorspace_settings.name
        replacement.pack()
        img.user_remap(replacement)
        bpy.data.images.remove(img)
        bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True)
    print("ATLAS",digest(old),digest(data))


if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    handoff(*[Path(x).resolve() for x in sys.argv[-2:]])
