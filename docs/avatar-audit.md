# Local avatar checks and skirt previews

Use this when a character has a bilateral blink, identifiable face materials or
a Mazat skirt. No hosted inference or character library is required. The tool
does not infer eyelids or clothes from a single atlas.

Put the files under an existing task's `artifacts/` directory. Give file
names only. Use a fresh output task for a different source.

```sh
openfigura avatar-audit "$TASK" --artifact actor.glb
openfigura avatar-audit "$TASK" --artifact actor.vrm --motion poses.json
openfigura avatar-audit "$TASK" --artifact actor.glb --preview
```

For MCP use `figura_avatar_audit` with the same arguments.

```json
{"task_root":"/absolute/task","artifact":"actor.glb","preview":true}
```

The face check uses the Python standard library. The skirt worker requires
Node 22.13+ and the following local modules. To install from an existing npm
cache into a dedicated directory, use these commands. With an empty cache the
offline install fails. The audit never installs packages.

```sh
npm install --offline --ignore-scripts --no-audit --no-fund --prefix "$PWD/.local/mazat" \
  three@0.180.0 fast-png@8.0.0 fflate@0.8.4 iobuffer@6.0.2
export OPENFIGURA_MAZAT_MODULES="$PWD/.local/mazat/node_modules"
```

Set the same environment for the MCP server. Only point it at trusted packages.
Missing dependencies produce an unavailable skirt result.

## Interpret the report

- Read `status` for the input, then `preview.status` for a requested derivative.
  A rejected input stays rejected even when the derivative improves. An
  incomplete result means some evidence is missing. A failed worker writes a
  diagnostic log. No status grants visual approval.
- `directory` is relative to the task. Each invocation creates a unique folder
  under `diagnostics/`. Inspect `report.json`, each garment's per-key JSON and
  any `recheck/` files. Treat rejected candidates as failure evidence.
- Blink uses VRM 1.0 preset blink bindings or a uniquely named Blink or
  Fcl_EYE_Close target, including sparse POSITION streams. The seven Mazat
  material labels identify the skin, eyebrow, eye line, iris, highlight, sclera
  and mouth. Local offsets in mm describe a full blink before skinning. They
  cannot measure iris occlusion, likeness, seams, self-intersection or timing.
- Skirts require a single skinned Body node, dense indexed streams, Mazat
  fabric metadata and identifiable body skin in metres. Separate trousers
  can return not_applicable. Unknown garments and unlabeled faces stay unknown.
  Use a single animation with common times for all evaluated joint tracks,
  including both thigh and shin rotations. Embedded PNG alpha is supported.
  Alternatively a VRM can take 1–1200 normalized pose samples in
  `frames[].pose`. Supply leftUpperLeg, leftLowerLeg, rightUpperLeg and
  rightLowerLeg, each with a unit `rotation` array in x,y,z,w order.
- Review if the visible central panel has over 1% flipped area, over 15%
  severely compressed area (signed area ratio below 0.35), or the sampled
  skirt and exposed body surfaces intersect over 5 mm of total line length.
  This last number measures intersection length, not penetration depth.
  Inspect the entire clip, including frames between keys, from multiple views.

## Experimental preview

For one identified skirt on a baked GLB with no existing Body targets, the
preview estimates front-panel support from the two hip rotations. It maps
displacements back through the original skin matrices and writes position
morphs in a separate candidate.glb. It preserves existing joint weights,
textures, facial targets and bone tracks. The variant is clip-specific.
A new action needs another evaluation. No physics, normal regeneration,
hair contact, continuous collision guarantee or game-engine certification
is included. The preview supports at most 128 affected keys and 8 million
primitive vertex samples. A remaining warning or any increase in a measured
metric at a sampled key rejects it. Replay the candidate before using it.

The only validation so far uses a synthetic fixture and one Mazat base
with outfit variants. Deep crouching, sitting and high knees still fail.
The single-atlas Xiaoman GLB cannot use this garment correction.
