#
# For licensing see accompanying LICENSE file.
# Copyright (C) 2022 Apple Inc. All Rights Reserved.
#
# This code accompanies the research paper: Upchurch, Paul, and Ransen
# Niu. "A Dense Material Segmentation Dataset for Indoor and Outdoor
# Scene Parsing." ECCV 2022.
#
# This example shows how to predict materials.
#

# Adapted from apple-aiml-research/ml-dms-dataset a379a63, inference.py.
# Notices in ../_vendor/dms-{LICENSE,ACKNOWLEDGMENTS}.txt.
import hashlib
import json
import math
import sys
from pathlib import Path

MODEL_SHA256 = "4261c0d88922c48116c4f5c4d5a04f6be25077d5b6840b2ff7f0aa068b5d9421"
NAMES = [
    "Animal skin",
    "Bone/teeth/horn",
    "Brickwork",
    "Cardboard",
    "Carpet/rug",
    "Ceiling tile",
    "Ceramic",
    "Chalkboard/blackboard",
    "Clutter",
    "Concrete",
    "Cork/corkboard",
    "Engineered stone",
    "Fabric/cloth",
    "Fire",
    "Foliage",
    "Food",
    "Fur",
    "Gemstone/quartz",
    "Glass",
    "Hair",
    "Ice",
    "Leather",
    "Metal",
    "Mirror",
    "Paint/plaster/enamel",
    "Paper",
    "Photograph/painting",
    "Plastic, clear",
    "Plastic, non-clear",
    "Rubber/latex",
    "Sand",
    "Skin/lips",
    "Sky",
    "Snow",
    "Soil/mud",
    "Stone, natural",
    "Stone, polished",
    "Tile",
    "Wallpaper",
    "Water",
    "Wax",
    "Whiteboard",
    "Wicker",
    "Wood",
    "Wood, tree",
    "Asphalt",
]
COLORS = [
    [188, 188, 137],
    [0, 188, 0],
    [188, 188, 0],
    [0, 0, 188],
    [188, 0, 188],
    [0, 188, 188],
    [241, 241, 241],
    [0, 137, 137],
    [225, 0, 0],
    [137, 188, 0],
    [225, 188, 0],
    [137, 0, 188],
    [137, 188, 188],
    [225, 188, 188],
    [0, 137, 0],
    [188, 137, 0],
    [137, 225, 188],
    [188, 137, 188],
    [0, 137, 188],
    [188, 225, 0],
    [188, 225, 188],
    [137, 137, 0],
    [137, 225, 0],
    [225, 225, 0],
    [225, 137, 188],
    [0, 225, 0],
    [0, 0, 137],
    [188, 0, 0],
    [0, 188, 137],
    [188, 0, 137],
    [0, 0, 225],
    [225, 188, 137],
    [0, 188, 225],
    [188, 188, 225],
    [225, 0, 137],
    [225, 225, 188],
    [137, 0, 225],
    [137, 188, 225],
    [225, 188, 225],
    [0, 137, 225],
    [188, 137, 137],
    [188, 188, 188],
    [188, 225, 137],
    [137, 0, 0],
    [188, 137, 225],
    [137, 137, 137],
]


def summarize(labels, visible, names):
    import numpy as np

    if labels.shape != visible.shape or not visible.any():
        raise ValueError("Missing or inconsistent foreground")
    if labels.dtype.kind not in "iu" or labels.min() < 0 or labels.max() >= len(names):
        raise ValueError("Invalid DMS output")
    ids, counts = np.unique(labels[visible], return_counts=True)
    return {names[i]: int(c) for i, c in zip(ids, counts)}


def run(checkpoint, folder):
    import numpy as np
    import torch
    from PIL import Image

    # Load only the pinned official CPU archive, never a caller-supplied pickle.
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != MODEL_SHA256:
        raise ValueError("Unrecognized DMS46 checkpoint")
    torch.set_num_threads(3)
    model = torch.jit.load(str(checkpoint), map_location="cpu").eval()
    reports = {}
    value_scale = 255
    mean = [0.485, 0.456, 0.406]
    mean = [item * value_scale for item in mean]
    std = [0.229, 0.224, 0.225]
    std = [item * value_scale for item in std]

    for view in ("front", "side"):
        source = Image.open(folder / (view + ".png")).convert("RGBA")
        white = Image.new("RGBA", source.size, (191, 191, 191, 255))
        img = np.asarray(Image.alpha_composite(white, source).convert("RGB"))
        new_dim = 512
        h, w = img.shape[0:2]
        scale_x = float(new_dim) / float(h)
        scale_y = float(new_dim) / float(w)
        scale = min(scale_x, scale_y)
        new_h = math.ceil(scale * h)
        new_w = math.ceil(scale * w)
        img = Image.fromarray(img).resize((new_w, new_h), Image.Resampling.LANCZOS)
        img = np.array(img)

        image = torch.from_numpy(img.copy().transpose(2, 0, 1)).float()
        image = (image - torch.tensor(mean)[:, None, None]) / torch.tensor(std)[:, None, None]
        with torch.no_grad():
            prediction = model(image.unsqueeze(0))[0].cpu()[0, 0].numpy()
        visible = (
            np.asarray(source.getchannel("A").resize((new_w, new_h), Image.Resampling.NEAREST)) >= 128
        )
        reports[view] = summarize(prediction, visible, NAMES)
        colors = np.take(np.asarray(COLORS, dtype=np.uint8), prediction, axis=0)
        mask = Image.fromarray(colors)
        mask.putalpha(Image.fromarray(visible.astype("uint8") * 255))
        mask.save(folder / (view + "-labels.png"))
        Image.fromarray(np.where(visible, prediction, 255).astype("uint8")).save(
            folder / (view + "-ids.png")
        )
    legend = [dict(id=i, name=name, rgb=COLORS[i]) for i, name in enumerate(NAMES)]
    (folder / "legend.json").write_text(json.dumps(legend, indent=2))
    (folder / "views.json").write_text(json.dumps(reports, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
