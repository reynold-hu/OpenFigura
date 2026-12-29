# Material evidence for external agents

For a task containing a self-contained GLB, install the fullbody extra
(includes Pillow). Run the inexpensive inspection first.

    openfigura material-probe TASK --artifact model.glb

The report lists declared materials and reads the green roughness and
blue metallic channels multiplied by the corresponding factors, following
[glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#metallic-roughness-material).
Medians count every texel including padding. They describe the authored
atlas, not visible area, composition, mass or stiffness. This path supports
embedded PNG, JPEG and WebP textures up to 4096² pixels, sampled at 8 bits.
Extensions are listed but their shading semantics are not evaluated.

## Optional two-view diagnostics

Install Blender and a separate local Python with PyTorch, Pillow and NumPy.
Obtain the [official pretrained DMS46 model](https://github.com/apple-aiml-research/ml-dms-dataset)
and review its terms. Set these environment variables in the host launching
OpenFigura. Do not accept a checkpoint path from an agent request.

    export OPENFIGURA_DMS_MODEL=/absolute/path/DMS46_v1.pt
    export OPENFIGURA_DMS_PYTHON=/absolute/path/to/python
    openfigura material-probe TASK --vision --facing 180

Use MCP `figura_material_probe` with an absolute `task_root` and
`vision=true`. Adjust facing to the model's convention. The default is
180 for Pixal. The worker checks the model hash and uses CPU inference.
Each invocation writes a fresh task-relative diagnostics directory.
Inspect report.json and vision.status. Missing weights report unavailable.
A failed render or inference must not be treated as negative evidence.

For front and side, inspect the render, the colored labels and the ID PNG
(255 is background). IDs index legend.json. Pixels with alpha below 128
are excluded. The summary reports proportions of the visible foreground,
never confidence or accuracy. Different views see different surfaces.
Disagreement is a cue for inspection, not proof of error. These masks
are 2D image coordinates, without occluded triangles or 3D correspondence.

## Decisions before animation

| Observation | Independent evidence needed | Action to test |
|---|---|---|
| A metallic or painted plate | Separate shell, joint axis, clearance | Rigid parent and distance preservation under rotation |
| Coat or scarf | Separate garment, seams, pins, body mesh | Cloth bake and layer checks during motion and settling |
| Hair | Root anchors and free tips | Secondary motion and collision with collar and shoulders |
| Skin near a moving jaw | Jaw profile, bone weights, expression rig | Measure head-relative displacement on a neutral clip |

Never assign physical behavior based on a color or a predicted class alone.
Keep `physics=unassigned` until component evidence is independently checked.
The probe does not edit any material, weights, bone or simulation.

## Sources and results

[Blender Skills](https://github.com/arjun988/blender-skills/tree/357fc8f940ecebb71ded65d114c1f4b8ee115c26/.claude/skills)
separates materials, cloth, grooming and QA. Its checklists informed the
review sequence. [MaterialX](https://github.com/AcademySoftwareFoundation/MaterialX)
is a candidate for exchanging shader graphs. No MaterialX adapter is included.

On the four fullbody-02 scans, each GLB has a single unnamed material.
DMS identified the elderly character's face and clothing but labeled much
of the hair as fabric. On heavy armor, opaque plastic covered 68.4% of
front pixels and 2.6% from the side. The model is unsuitable as the sole
source of rigging decisions for these stylized assets.
