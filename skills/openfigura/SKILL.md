---
name: openfigura
description: Use OpenFigura to preflight a reference, generate and inspect local 3D assets, preview a character rig, diagnose skin or cloth deformation, check printability, or prepare a reviewed delivery. Supports stdio MCP and shell tools.
---

# OpenFigura

Use the host's existing model and tools. Run the installed `openfigura-mcp`
over stdio or invoke `openfigura` with arguments. No browser, provider
credentials or OpenCode process is required. Discover the installed schema
with MCP `tools/list` or CLI `--help`. The CLI command `new` maps to
`figura_new_task`. Other command names map to `figura_` plus the name with
hyphens replaced by underscores. Check the actual parameter names.

## Start at the right stage

- For a new image, run `figura_preflight(image_path=...)` with its absolute
  path. Stop on errors. Explain any warnings about crop, resolution or
  alpha. Check eyes, hair, borders and cutout before inference. Use one
  view per single-image request.
- For an existing task, open its `provenance.json` and read the latest
  relevant entries. Reuse the root and source hash. Do not create another
  task over the same folder. An arbitrary GLB may be suitable for inspection
  but incompatible with the standing Pixal preview.
- For a shader request alone, use `figura_material_plan(style="clay")` or
  `figura_material_plan(style="jelly", clear=true)`. Default scope is all.
  Require matching masks for shoes or coat. This returns settings only.
  Do not describe it as applied shading, physics or an animation.
- For an environment check, use `figura_backends` or `figura_syscheck`.
  Report unavailable components and their reasons. Do not install models,
  enable restricted weights or start inference as part of a dry run.

## Generate one candidate

1. Call `figura_new_task` with `image_path` and an absolute `out_dir`.
   Omit `name` for concurrent clients. Save the returned `task_root`
   (CLI field `root`) and `input_sha256`.
2. Call `figura_generate` with that root, backend, seed and `dry_run=true`.
   Inspect `blockers` and `would_proceed`. A plan does not produce a model.
3. If generation was requested and the plan is clear, repeat with
   `dry_run=false`. The call blocks. After a disconnect, check for an
   active process, completed output and corresponding ledger entry before
   retrying. Assign different candidates their own task directories.
4. Call `figura_inspect`. Stop on structural failure. Use `figura_render`
   with the backend's facing convention (180 degrees for Pixal). Show the
   user actual front, side, three-quarter and back views.
5. For reference projection, retain the original camera and image evidence.
   A design lock requires a verified `refine_texture` result. Freeze only
   when requested. Locking blocks regeneration in that task. A calibrated
   front comparison cannot certify hidden surfaces.

## Check material evidence before assigning movement

Use `figura_material_probe(task_root=...)` to inspect actual GLB shader
factors and atlas medians. For optional local DMS46, add `vision=true`
and check `vision.status`. Compare front and side masks, note conflicts
and report unknowns. A single atlas can cover skin, clothing and hair.
Pixel area is not confidence. Treat 2D labels as hypotheses only.

- For rigid plates, verify shell connectivity, hinges and clearance.
- For cloth, verify seams, pinned vertices, the body and the layer order.
- For hair, identify roots and free tips before planning secondary motion.
- For a stretching face, compare the jaw against the rigid head transform
  on the same neutral frames. Preserve wrinkles and the original rest pose.
- Leave physics unassigned when evidence is missing. The probe performs
  no automatic binding, cloth or rigid-body changes.

## Validate the requested use

| Need | Operations and limits |
|---|---|
| Standing character | `figura_fullbody` on a compatible static Pixal GLB with `profile="humanoid"` or `"armor"`. Requires the fullbody extra and Blender on PATH. |
| Rigged Blender scene | `figura_skin_repair` needs explicit arm root names. Use a task-local copy. Review the original and candidate separately. |
| Separate garment objects | `figura_cloth_repair` needs the body mesh name and a list of distinct garment names. The candidate replaces garment morphs on the copy. Verify layer contacts and playback. |
| Game runtime | Inspect mesh budget, UVs, skin, topology and animation after re-import. Use `figura_mesh`, `figura_bake`, `figura_pack` when supported. |
| Print | Run `figura_print_check` with declared units and build dimensions. Report open edges and missing thickness measurements. |

Read the returned status even if the command exited successfully. For a
full-body result, join `directory` to the task root. Inspect `profile.json`
and `audit.json` if present. Find worst stretch frames and report contact
regions, counts and measurement limits. Show actual motion frames if
available. Do not confuse a static render with animated evidence.
The 11 sampled region pairs miss upper arms, mixed-region triangles,
within-region intersections and motion between frames.

## Handoff

Return paths, source and candidate hashes, parameters, tool status, missing
checks and the next actionable step. Keep rejected and incomplete results
isolated. A technical pass or `needs_review` leaves `visual_approval`
pending. Record only a real human verdict for the exact reviewed artifact.
Publish only when requested with matching approval. Preserve prior ledgers.

## Match a face patch to its surrounding texture

If a forehead or jaw seam persists on an unlit BaseColor render, compare
the unprojected atlas, the projection mask and the same pose under neutral
gray material. When the seam comes from masked projection, compare a fresh
`figura_refine_texture` candidate with `tone="local"` and the original
calibrated `roi_mask` against the default raw result. Keep the same light,
camera and motion. Inspect eyelids, brows, lips and jewelry. Reject
mismatched feature placement separately. The tone adjustment changes
BaseColor only and cannot repair the mesh or reconstruct true albedo.

For doubled eye outlines in a single frontal human portrait, try
`figura_refine_texture` with `tone="portrait"`, the calibrated `views_dir`,
its face `roi_mask`, and `portrait_source` set to the original higher-resolution
image of the same capture. Compare with local tone in the same pose. Report
alignment failures. Keep the source identity, no generated replacement face.
For motion LOD trials use `figura_pack` with `keep_animation_sampling=true`
inside `params`. Check actual triangle counts, topology, per-frame collisions,
edge stretch, face close-ups and target-engine playback for each output.
A pack pass alone does not clear an animation rejection.

For a standing human with two visible dark eyes, the optional character extra
supports `figura_fullbody(finish=true, profile="humanoid")`. Keep base.glb,
motion.glb and audit.json. Compare `binding.topology` against `finish.topology`.
Report current and frozen-label contacts, eye contacts and peak doubled edges.
Check `finish.eye_mode`. In `source` mode show the exact original beside the
frontal and oblique renders. Check a half blink and full closure for
stationary lashes, exposed sclera and lid seams. If a side reports
`raised_lash`, inspect the temple and hair on that side as well. In
`preserve` mode the tool keeps the existing eyes and skips eye animation.
Never substitute a similarly named reference. Do not call null eye checks a pass.
Inspect wrist clearance, soles and hem in Blender. Review every LOD separately.
