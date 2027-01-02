"""OpenFigura MCP server (stdio): the same engine verbs as MCP tools.

Run with `openfigura-mcp` and register in any MCP-capable client, e.g.
opencode's opencode.json:

    {"mcp": {"openfigura": {"type": "local",
      "command": [".venv/bin/openfigura-mcp"], "enabled": true}}}

Generation blocks until the backend returns. Allow a long client timeout
and inspect the task ledger before retrying an interrupted call.
"""
from __future__ import annotations

from pathlib import Path

from openfigura.core import engine, registry
from openfigura.core.task import Task


def build():
    try:
        from mcp.server.mcpserver import MCPServer as _Server  # mcp >= 2
    except ImportError:
        try:
            from mcp.server.fastmcp import FastMCP as _Server  # mcp 1.x
        except ImportError as exc:
            raise SystemExit(
                "MCP extra not installed: pip install 'openfigura[mcp]'") from exc

    app = _Server("openfigura")

    @app.tool(description="Measure per-material blink deltas and Mazat skirt deformation. "
              "Use task artifact filenames for GLB/VRM and optional normalized VRM pose JSON. "
              "preview=true tries a separate corrective on a baked single-skirt GLB. Review both statuses.")
    def figura_avatar_audit(task_root: str, artifact: str = "model.glb", motion: str | None = None,
                            preview: bool = False) -> dict:
        return engine.avatar_audit(Task.open(Path(task_root)), artifact, motion, preview)

    @app.tool(description="Inspect GLB PBR factors and maps. vision=true renders front and side for optional DMS46. "
              "Advisory image labels never authorize physics changes.")
    def figura_material_probe(task_root: str, artifact: str = "model.glb", vision: bool = False,
                              facing: int = 180) -> dict:
        return engine.material_probe(Task.open(Path(task_root)), artifact, vision, facing)

    @app.tool(description="Experimental full-body skin and motion for an upright Pixal GLB. "
              "Use profile armor for armored bipeds or humanoid for people. Use finish=true on humans for topology repair and skin limits. Set preserve_face=true with finish=true to skip eye and socket reconstruction (no gaze). Add surface_blink=true for a reversible painted blink. With finish=true, trim_support=true can remove a thin shared base and flatten soles. Blinking eyes require a linked original image. Inspect finish.eye_mode. Returns sampled collision and stretch diagnostics.")
    def figura_fullbody(task_root: str, artifact: str = "model.glb", profile: str = "humanoid", finish: bool = False,
                        preserve_face: bool = False, trim_support: bool = False,
                        surface_blink: bool = False) -> dict:
        return engine.fullbody(Task.open(Path(task_root)), artifact, profile, finish=finish, preserve_face=preserve_face,
                               trim_support=trim_support, surface_blink=surface_blink)

    @app.tool(description="Bake garment corrections on a copy of a task .blend and audit every frame. "
              "Provide distinct mesh object names. Rejected results are diagnostic only.")
    def figura_cloth_repair(task_root: str, body: str, garments: list[str],
                            artifact: str = "model.blend") -> dict:
        return engine.cloth_repair(Task.open(Path(task_root)), body, garments, artifact)

    @app.tool(description='[core] Bake high-to-low tangent normals, AO and optional lighting-free albedo with CPU Blender. '
              'Static models before rigging; target must have UVs. Preserves sources and emits GLB/Blend/PNGs/report.')
    def figura_bake(task_root: str, source: str, artifact: str, resolution: int = 512,
                    samples: int = 16, maps: list[str] | None = None,
                    cage_extrusion: float = .01, ray_distance: float = .1) -> dict:
        return engine.bake(Task.open(Path(task_root)), source, artifact,
                           {'resolution': resolution, 'samples': samples,
                            'maps': maps if maps is not None else ['normal','ao'],
                            'cage_extrusion': cage_extrusion, 'ray_distance': ray_distance})

    @app.tool(description='[core] Persist a workflow request for later execution. '
              'This foundation API does not start a backend or claim model generation.')
    def figura_workflow_submit(task_root: str, request: dict) -> dict:
        return engine.workflow_submit(Task.open(Path(task_root)), request)

    @app.tool(description='[core] Read persistent stage state and hash-linked asset references.')
    def figura_workflow_status(task_root: str, stage_id: str | None = None) -> dict:
        return engine.workflow_status(Task.open(Path(task_root)), stage_id)

    @app.tool(description='[core] Cancel a queued workflow request; active processes are not killed.')
    def figura_workflow_cancel(task_root: str, stage_id: str) -> dict:
        return engine.workflow_cancel(Task.open(Path(task_root)), stage_id)

    @app.tool(description='[core] Create a fresh attempt after failure or queued cancellation; preserve old evidence.')
    def figura_workflow_resume(task_root: str, stage_id: str) -> dict:
        return engine.workflow_resume(Task.open(Path(task_root)), stage_id)

    @app.tool(description="[core] List generation/render backends and probe availability (including backend notes).")
    def figura_backends() -> dict:
        out = {}
        for bid, desc in registry.available().items():
            caps = registry.probe(bid)
            out[bid] = {"description": desc, "available": caps.available,
                        "hardware": caps.hardware, "reason": caps.reason or None,
                        "notes": caps.notes or None}
        return out

    @app.tool(description="[core] Stage an image in a fresh task. Omit name for unique IDs. Existing directories are refused.")
    def figura_new_task(image_path: str, out_dir: str = "tasks",
                        name: str | None = None) -> dict:
        task, digest = engine.new_task(Path(image_path), Path(out_dir), name)
        return {"task_root": str(task.root), "task_id": task.id, "input_sha256": digest}

    @app.tool(description="[core] Deterministic input-quality checks (resolution, alpha, "
              "aspect, format). Run BEFORE figura_generate; errors mean generation "
              "would waste a long run. Warnings are advisory.")
    def figura_preflight(image_path: str, face: bool = False) -> dict:
        from openfigura.core.preflight import preflight
        return preflight(Path(image_path), face=face)

    @app.tool(description="[core] Environment self-check: OS/arch/RAM/disk/GPU probe, "
              "backend availability, and a tiered verdict (ready/capable/blocked). "
              "Run once per machine before first generate.")
    def figura_syscheck() -> dict:
        from openfigura.core.syscheck import check
        return check()

    @app.tool(description="[core] Generate a 3D GLB from the staged image (pixal3d / triposg / hi3dgen). "
              "Runs preflight first and refuses on hard errors unless force=true. "
              "May take tens of minutes on CPU; report wall time honestly. "
              "dry_run=true returns the planned steps/budget and writes nothing.")
    def figura_generate(task_root: str, backend: str = "pixal3d",
                        seed: int | None = None, res: int | None = None,
                        steps: int | None = None, guidance_scale: float | None = None,
                        faces: int | None = None,
                        matte: str | None = None, atlas: int | None = None,
                        max_tokens: int | None = None, timeout_s: float | None = None,
                        force: bool = False, dry_run: bool = False) -> dict:
        params = {k: v for k, v in {
            "seed": seed, "res": res, "steps": steps, "guidance_scale": guidance_scale,
            "faces": faces, "matte": matte, "atlas": atlas,
            "max_tokens": max_tokens, "timeout_s": timeout_s,
        }.items() if v is not None}
        return engine.generate(Task.open(Path(task_root)), backend, params,
                               force=force, dry_run=dry_run)

    @app.tool(description="[experimental] Native Godot humanoid motion transfer plus Blender IK/contact gate. "
              "Requires skinned GLBs with matching bone names and Mixamo hand chains. "
              "Produces model-animated.glb only after integer-frame regional checks; no full cloth guarantee.")
    def figura_retarget(task_root: str, animation: str, artifact: str = "model-autorig.glb",
                       frames: int = 31, fps: int = 24) -> dict:
        return engine.retarget(Task.open(Path(task_root)),Path(animation),artifact,frames,fps)

    @app.tool(description="[experimental] External neural humanoid skeleton and skin prediction; no manual coordinates. "
              "Produces a separate static model-autorig.glb/.blend. "
              "MIA runtime/checkpoints required; no motion synthesis or automatic collision repair.")
    def figura_autorig(task_root: str, backend: str = "mia", device: str = "cpu",
                      seed: int = 42, query_chunk: int = 8192, artifact: str = "model.glb") -> dict:
        return engine.autorig(Task.open(Path(task_root)),backend,device,seed,query_chunk,artifact)

    @app.tool(description="[experimental] Experimental basic-human Rigify binding from explicit bone calibration. "
              "Preserves original and emits model-rigged.glb/.blend. "
              "Automatic skinning fails explicitly; capsule is an opt-in approximate method. "
              "No finger repair or finger chains.")
    def figura_rig(task_root: str, calibration: str,
                   skin_method: str = "automatic", artifact: str = "model.glb") -> dict:
        return engine.rig(Task.open(Path(task_root)), Path(calibration),
                          skin_method=skin_method, artifact=artifact)

    @app.tool(description="[experimental] MediaPipe FaceLandmarker (Tasks API, Apache-2.0 model) on a staged "
              "input image: 478 landmarks + blendshapes to face-landmarks.json. Honest limits: "
              "stylized or profile references may detect zero faces and that is recorded, "
              "never retried silently. The model asset is user-fetched; its SHA-256 is required "
              "and ledgered.")
    def figura_face_landmarks(task_root: str, image: str | None = None) -> dict:
        return engine.face_landmarks(Task.open(Path(task_root)), image=image)

    @app.tool(description="[experimental] Rasterise the facial oval from face-landmarks.json into an ROI mask "
              "PNG sized to the reference image; feed it to figura_refine_texture roi_mask to keep "
              "hair/clothing pixels out of face projections. Does not repair geometry.")
    def figura_face_mask(task_root: str, image: str | None = None,
                         output: str = "face-roi.png", expand: float = 0.06) -> dict:
        return engine.face_mask(Task.open(Path(task_root)), image=image,
                                output=output, expand=expand)

    @app.tool(description="[experimental] Rank the 52 ARKit-style blendshape scores already produced by "
              "figura_face_landmarks into face-expression-report.json. Pure bookkeeping: "
              "no new inference, no morph-target wiring yet.")
    def figura_face_expression_report(task_root: str, image: str | None = None,
                                      min_score: float = 0.3) -> dict:
        return engine.face_expression_report(Task.open(Path(task_root)), image=image,
                                             min_score=min_score)

    @app.tool(description="[experimental] Landmark registration of the CC0 MakeHuman face units onto a "
              "character: render landmarks + recorded orthographic camera + Umeyama fit. "
              "Built-in acceptance gate: the jawOpen field must concentrate on the head band "
              "(mean height fraction >= 0.75) or the alignment is refused and recorded.")
    def figura_expression_align(task_root: str, artifact: str = "model.glb",
                                view: str = "front") -> dict:
        return engine.expression_align(Task.open(Path(task_root)), artifact=artifact, view=view)

    @app.tool(description="[experimental] Write ARKit-named morph targets (real, individually scrubable in "
              "any DCC) onto the character from the registered CC0 face units, weighted by the "
              "reference blendshape scores. Needs expression_align first; output GLB is "
              "verified to carry exactly the channel count as morph primitives.")
    def figura_expressions(task_root: str, artifact: str = "model.glb",
                           output: str = "model-expressive.glb", min_score: float = 0.1,
                           intensity: float = 1.0) -> dict:
        return engine.expressions(Task.open(Path(task_root)), artifact=artifact,
                                  output=output, min_score=min_score, intensity=intensity)

    @app.tool(description="[experimental] Project the model's head band (top of the Z extent) into its "
              "calibrated generation view and write the convex silhouette as an ROI mask PNG. "
              "This is the stylized-character path where MediaPipe finds no face; feed the mask "
              "to figura_refine_texture roi_mask so only the head is repainted. Geometry unchanged.")
    def figura_head_roi(task_root: str, artifact: str = "model.glb", views: str | None = None,
                        output: str = "head-roi.png", head_fraction: float = 0.18,
                        expand: float = 0.08) -> dict:
        return engine.head_roi(Task.open(Path(task_root)), artifact=artifact, views=views,
                               output=output, head_fraction=head_fraction, expand=expand)

    @app.tool(description="[experimental] Project calibrated RGBA reference pixels onto BaseColor. "
              "Use tone=guarded to reduce colour spills on dark contours. Use tone=local with a face ROI mask to balance colour and soften seams. Writes a copy. "
              "For tone=portrait provide the face mask and the same higher-resolution photo in portrait_source. "
              "Does not fix geometry or recover physically correct albedo.")
    def figura_refine_texture(task_root: str, views_dir: str,
                              roi_mask: str | None = None,
                              strength: float = 1.0, tone: str = "raw",
                              portrait_source: str | None = None) -> dict:
        return engine.refine_texture(Task.open(Path(task_root)), Path(views_dir),
                                     Path(roi_mask) if roi_mask else None, strength, tone,
                                     Path(portrait_source) if portrait_source else None)

    @app.tool(description="[core] Render neutral multi-view frames (front/side/back/3-4) "
              "with headless Blender. Use facing=180 if the model front points +Y.")
    def figura_render(task_root: str, views: list[str] | None = None,
                      samples: int = 32, facing: int = 0,
                      artifact: str = "model.glb", frame: int = 1) -> dict:
        return engine.render(Task.open(Path(task_root)), views=views,
                             samples=samples, facing_deg=facing, artifact=artifact, frame=frame)

    @app.tool(description="[core] Structural GLB integrity report: meshes, triangles, "
              "attributes, PBR texture references.")
    def figura_inspect(task_root: str, artifact: str = "model.glb") -> dict:
        return engine.inspect(Task.open(Path(task_root)), artifact=artifact)

    @app.tool(description="[core] Final evaluation report: readiness scorecard plus optional "
              "Khronos glTF-Validator and trimesh external checks. Writes evaluation.json "
              "and evaluation-report.md for a human; aesthetics stay pending with the rubric.")
    def figura_evaluate(task_root: str, params: dict | None = None,
                        artifact: str = "model.glb") -> dict:
        return engine.evaluate(Task.open(Path(task_root)), params, artifact=artifact)

    @app.tool(description="[core] Preliminary asset readiness scorecard: evidence completeness, "
              "structure, input preflight, topology and delivery are scored 0-100 with "
              "transparent formulas. Never a visual quality verdict; aesthetics stay with "
              "the human rubric (docs/2026-10-17-face-quality-rubric.md).")
    def figura_score(task_root: str, params: dict | None = None,
                     artifact: str = "model.glb") -> dict:
        return engine.score(Task.open(Path(task_root)), params, artifact=artifact)

    @app.tool(description="[core] Local printability report for a GLB: open boundary edges, "
              "non-manifold edges, degenerate/duplicate faces, connected shells, overhang "
              "and bed-contact areas, and an optional build-volume fit. Wall thickness is "
              "an optional CPU proxy via OPENFIGURA_PYMESHLAB_PYTHON; without it the "
              "section reports unavailable with the reason. Read-only; nothing is repaired.")
    def figura_print_check(task_root: str, artifact: str = "model.glb",
                           params: dict | None = None) -> dict:
        return engine.print_check(Task.open(Path(task_root)), params,
                                  artifact=artifact)

    @app.tool(description="Freeze a verified projection or compare a rest asset to the locked front view. No visual approval.")
    def figura_design_lock(task_root: str, artifact: str="model-refined.glb", freeze: bool=False) -> dict:
        return engine.design_lock(Task.open(Path(task_root)), artifact, freeze)

    @app.tool(description="Plan clay or jelly Principled shader values. No file writes or motion generation. "
              "For coat or shoes supply the names of confirmed masks from the asset.")
    def figura_material_plan(style: str, scope: str = "all", masks: list[str] | None = None,
                             clear: bool = False, bounce: bool = False) -> dict:
        return engine.material_plan(dict(scope=scope, style=style, clear=clear, bounce=bounce), masks or [])

    @app.tool(description="Experimental arm separation for one rigged .blend. Review candidates only.")
    def figura_skin_repair(task_root: str, roots: list[str], artifact: str = "model.blend") -> dict:
        return engine.skin_repair(Task.open(Path(task_root)), roots, artifact)

    @app.tool(description='[core] Read-only skin weight diagnostics with explicit config families and pairs. Successful execution does not accept skin, deformation or collision quality.')
    def figura_skin_check(task_root: str, config: dict, artifact: str = 'model.glb') -> dict:
        return engine.skin_check(Task.open(Path(task_root)),config,artifact)

    @app.tool(description='[core] Fixed bone deformation diagnostics with full frames, peak tracked-region closeups and diagnostic blend. Explicit probes/bones/track_groups required. No skin or collision acceptance.')
    def figura_skin_probe(task_root: str, config: dict, artifact: str = 'model.glb') -> dict:
        return engine.skin_probe(Task.open(Path(task_root)),config,artifact)

    @app.tool(description="[core] Export verified artifacts + provenance to a delivery "
              "folder. Refuses if inspection reported problems. format 'glb' is "
              "stdlib; 'fbx'/'obj'/'stl'/'usd' convert the verified snapshot in an "
              "isolated Blender and ship a machine report naming what each format drops. "
              "fbx_preset authors a named engine orientation (blender/godot/unity/unreal); "
              "the manifest records the resolved axes and which claims are import-verified.")
    def figura_export(task_root: str, dest: str, format: str = "glb",
                      artifact: str = "model.glb", fbx_preset: str | None = None) -> dict:
        options = {'fbx_preset': fbx_preset} if fbx_preset else None
        return engine.export(Task.open(Path(task_root)), Path(dest), fmt=format,
                             artifact=artifact, options=options)

    @app.tool(description="[core] Record a human visual verdict (approved/rejected) pinned to "
              "the artifact's SHA-256. reviewer is a required human name/handle stored "
              "verbatim; the runner never infers approval. Refuses to overwrite an "
              "existing review.")
    def figura_review(task_root: str, verdict: str, reviewer: str,
                      note: str = "", artifact: str = "model.glb") -> dict:
        return engine.review(Task.open(Path(task_root)), verdict, reviewer,
                             note=note, artifact=artifact)

    @app.tool(description="[core] Deliver an approved artifact. Requires a recorded human "
              "review with verdict 'approved' and a matching SHA-256; refuses to "
              "overwrite an existing published delivery. The manifest records the "
              "approval and the publish event.")
    def figura_publish(task_root: str, dest: str, artifact: str = "model.glb") -> dict:
        return engine.publish(Task.open(Path(task_root)), Path(dest), artifact=artifact)

    @app.tool(description="[core] Compare two or more candidate GLBs structurally (SHA-256, "
              "bytes, inspection fields) and, when Pillow and matching renders exist, "
              "compose side-by-side PNGs. Writes compare.json; read-only otherwise.")
    def figura_compare(task_root: str, artifacts: list[str],
                       views: list[str] | None = None) -> dict:
        return engine.compare(Task.open(Path(task_root)), artifacts, views=views)

    @app.tool(description="[experimental] Skeleton and skin-weight transfer from a rigged GLB onto a "
              "matching static GLB of the same character (isolated Blender; rest-pose "
              "nearest-surface barycentric blend, top-N influences). Refuses non-overlap "
              "poses and never touches inputs; output is model-<stem>-transferred.glb plus "
              "a machine report. Weights are not deformation-tested: posed review required.")
    def figura_transfer_rig(task_root: str, source: str, artifact: str = "model.glb",
                            params: dict | None = None) -> dict:
        return engine.transfer_rig(Task.open(Path(task_root)), source, artifact=artifact,
                                   params=params)

    @app.tool(description="[core] Static mesh operation in an isolated process: "
              "segment (topology connected components only; measured not semantic parts) | optimize (decimate) | "
              "retopo (Blender QuadriFlow or backend='instant-meshes' BSD-3 quad retopo) | collision (convex hulls) | uv "
              "(smart project). Preserves the source, emits <stem>-<operation>.glb plus a machine report. "
              "Retopo/UV replace topology or UVs: texture rebake required, no bake here. "
              "use_case fills retopo target_faces / optimize ratio from a named budget "
              "(see figura_presets) only when params leave them unset; resolved values are ledgered.")
    def figura_mesh(task_root: str, operation: str, params: dict | None = None,
                    artifact: str = "model.glb", use_case: str | None = None,
                    backend: str = "blender-mesh-tools") -> dict:
        return engine.mesh(Task.open(Path(task_root)), operation, params,
                           artifact=artifact, use_case=use_case, backend=backend)

    @app.tool(description="[core] Game/WebGL GLB runtime optimization & optional meshopt packing via "
              "external gltfpack (MIT). Preserves source, emits <stem>-packed.glb + machine report, "
              "and refuses topology regressions unless allow_topology_regression=True is passed explicitly. "
              "Use params.keep_animation_sampling=true to disable resampling. Changes to clip names, "
              "skin count or joint count are always rejected.")
    def figura_pack(task_root: str, params: dict | None = None,
                    artifact: str = "model.glb") -> dict:
        return engine.pack(Task.open(Path(task_root)), params, artifact=artifact)

    @app.tool(description="[core] 3D-printing watertight manifold cleanup (operation='watertight') or "
              "planar split-to-print (operation='split') via external manifold3d (Apache-2.0). "
              "Preserves source, validates output printability, and writes per-part metrics & assembly notes.")
    def figura_print_prep(task_root: str, operation: str, params: dict | None = None,
                          artifact: str = "model.glb") -> dict:
        return engine.print_prep(Task.open(Path(task_root)), operation, params, artifact=artifact)

    @app.tool(description="[core] Read the use-case default table (game/animation/print/vr_ar/"
              "product_display/general) with each budget's stated basis and the operations "
              "that apply it. Data only: nothing executes.")
    def figura_presets() -> dict:
        return engine.presets()

    @app.tool(description='[core] Rebase a static GLB to ground (feet at glTF Y=0) or bounding-box centre. '
              'Preserves original geometry/UV/normal/material bytes through a root translation. '
              'Run before rigging; skin, animation, morph and unsupported scene layouts are refused.')
    def figura_pivot(task_root: str, mode: str = 'ground', artifact: str = 'model.glb') -> dict:
        return engine.pivot(Task.open(Path(task_root)),mode,artifact)

    @app.tool(description="[nc-gated][experimental] Text-to-motion on a rigged GLB via an external generator "
              "(backend 'unimate': UniMate, MIT code but CC BY-NC 4.0 weights — every call "
              "must pass accept_nc_license=True explicitly and the acceptance is ledgered). "
              "The generator never self-certifies: every clip is re-imported and must pass "
              "the same regional contact gate the retarget verb uses; only a gated clip is "
              "delivered as model-motion.glb, all failures are quarantined with reports. "
              "Upstream stops for joint-label/facing review until you pass annotation=. "
              "regions={'a':[...],'b':[...]} pins the gate's contact pair (deform-group names) "
              "instead of auto-derivation; recorded verbatim in the ledger.")
    def figura_animate(task_root: str, prompt: str, backend: str = "unimate",
                       repetitions: int = 3, cfg_scale: float = 3.0, seed: int = 42,
                       artifact: str = "model-autorig.glb", annotation: str | None = None,
                       accept_nc_license: bool = False, regions: dict | None = None) -> dict:
        return engine.animate(Task.open(Path(task_root)), prompt, backend=backend,
                              repetitions=repetitions, cfg_scale=cfg_scale, seed=seed,
                              artifact=artifact, annotation=annotation,
                              accept_nc_license=accept_nc_license, regions=regions)

    @app.tool(description="[core] Execute one engine verb under a durable workflow stage: "
              "inputs are hash-verified task-local asset references, the verb runs in a private "
              "sandbox, and a pass names the exact output bytes it produced. Identical verified "
              "requests reuse the cached pass without re-running the backend.")
    def figura_execute(task_root: str, step: str, inputs: list[dict],
                       params: dict | None = None) -> dict:
        return engine.execute(Task.open(Path(task_root)), step, inputs, params)

    return app


def main() -> None:
    build().run()


if __name__ == "__main__":
    main()
