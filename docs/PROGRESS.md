# Progress log

Facts only, newest first. Each entry names the command or artifact that
proves it. Intentions live in `ROADMAP.md`, not here.

## 2027-01-02 · avatar-audit-01

Local evidence in `.local/runs/avatar-audit-01` (G), with inputs copied
from mazat-local-01 and rest-blink-01. No remote generation. Visual review
pending. See [agent usage](avatar-audit.md) and the pinned MIT subset
[manifest](../src/openfigura/_vendor/mazat/SOURCE.json).

- With OPENFIGURA_MAZAT_MODULES set to the sibling mazat-local-01/runtime/node_modules,
  run `bash "$G/check.sh"` from the checkout with the variables defined below.
  It calls `openfigura avatar-audit "$G/trial" --artifact chestnut.glb --preview`,
  VRM pose checks and real stdio MCP. Each run adds a fresh ledger entry.
  The previous native scorer matched the audited metrics on all 121 mapped
  and 477 native samples. The Mazat Face primitive groups report maximum
  displacements of 45.292 mm for eye line and 0.143 mm for iris at full blink.
  The Xiaoman single atlas returned incomplete. The trousers in wave.glb
  returned not_applicable for the skirt. No new likeness claim.
- Static weight experiment failed. Four additional running samples had
  warnings (451, 462–464, see final-static.json). The pose-dependent
  correction uses front-panel sharing and inverse skin transforms. CLI,
  MCP and the extracted offline wheel produced the same candidate SHA-256.
  Original BIN prefix, nodes, materials, skin and joint channels retained.
  Reopened candidate has 28 corrective keys. Original warning frames 58–76,
  flipped area peak 20.5%, compression peak 27.1%, intersection length 0 mm.
  Candidate has no warnings at the 121 keys. Input remains rejected.
- Native stress GLB uses independent poses, not a continuous take.
  Both original and corrected GLB rejected at 473–476. Crouch still has
  1003 mm total intersection length. Sit flip falls from 25.7% to 20.5%
  but contact remains 221 mm. Left and right high knees compress 22.3%
  and 18.1%. See final-stress.json and stress-review/frames/.
- Run the commands below from the checkout to inspect the archived batch.
  result/run.sh records Blender import and reopen, with 121 finite mesh
  evaluations and Cycles frames 0, 23, 66 and 102. result/review.mp4 uses
  two real GLBs rendered with Three.js, 120 frames at 24 fps. Unlit
  materials differ from the upstream toon viewer. Rasterization differences
  outside the corrective window affected up to 98 of 312000 pixels per side.
  No cloth simulation, subframe check or visual approval.
- `python -m pytest tests -q` with the local runtime gave 870 passed
  (final-tests.log). Offline wheel build in build.log, extracted CLI in
  wheel-test.log. The initial preview guard was too narrow for a flared
  hem (preview.json). The replacement tests inverse reprojection and bounds
  displacements by the pivot orbit. Score thresholds are unchanged.

```sh
export G="$PWD/.local/runs/avatar-audit-01" C="$PWD/.local/runs/mazat-local-01"
export P="$PWD/.venv/bin/python" J="$C/runtime" OPENFIGURA_MAZAT_MODULES="$C/runtime/node_modules"
(cd "$G" && "$P" evidence.py)
```

## Design lock 01 — static review, motion rejected

Under .local/runs/design-lock-01, character/provenance.json links the staged
golden xiaoman-front PNG through the prior Pixal3D task xiaoman-regen
(2026-10-09-xiaoman-detail-review). Reused matching matte, geometry, cameras
and the 52-bone donor from 2026-10-09-skin-probe-tool/tasks/real-high.
Replay used full photo-paint, engine.transfer_rig, design-lock --freeze,
design-lock --artifact model-refined-transferred.glb, skin-repair with
--artifact rig.blend --root mixamorig:LeftArm --root mixamorig:RightArm.
The source GLB without projection failed the design check. For the static
candidate, front silhouette IoU 0.97873 and mean shared foreground base-color
absolute error 0.0190 relative to the calibrated source. This is an in-view
diagnostic only. No semantic or identity classifier. No approved delivery.

Motion evidence uses repair-8aded0fec493449089fe945d8dec2e37 (preserved rest
shape) and tools/xiaoman_stress.py, tools/check_repair_contacts.py,
studio-control check, tools/design_preview.py and tools/design_verdict.py.
Automatic post-repair check independently rerun on repair-d7fd28faab2a45b89e1d1a54894b258a.
Both had 0.99980 frozen silhouette IoU. 96 frames with arm/trunk intersections,
11 hand/body, zero severe stretch. Keep rejected. 46 focused tests passed.
Review with `.venv/bin/python -m openfigura.web --port 7882 --tasks-dir .local/runs/design-lock-01/tasks --design-review .local/runs/design-lock-01`. comparison.mp4 shows original, actual
lit static GLB and animated diagnostic candidate. No template or manual repair.

## Character rebuild 01 — comparison only, both routes rejected

Grid trial 6179c55a in .local/runs/2026-12-14-grid retained proximal seams
and regressed (4506/1502/2244 severe peaks, arms 96/96). Removed that change.
Restored worker SHA 99d908e67ef4a9af797f20aac1ab5eceabf13954be915975cd3ec47e3e7cf166
matching control 16e8e2c9, also 96/96 on extended arm contacts.

Local batch .local/runs/character-rebuild-01 uses a pre-existing user's MPFB
template, calibrated source reference and projected Mixamo rig. No hand-edited
candidate used. Blender 5.2.2 from repository root, fresh directories only.

    blender -b --factory-startup --disable-autoexec ../tarotist-xiaoman/art/experiments/2026-10-04-platform-character-trials/mpfb/xiaoman-B.blend --python-exit-code 1 -P tools/template_trial.py -- .local/runs/2026-12-13-tool-only/source/input/texture-reference/input.png .local/runs/2026-12-13-tool-only/projected.blend .local/runs/character-rebuild-01/trial7
    blender -b --factory-startup --disable-autoexec .local/runs/character-rebuild-01/trial7/motion.blend --python-exit-code 1 -P tools/template_check.py
    blender -b --factory-startup --disable-autoexec .local/runs/2026-12-14-grid/repair/diagnostics/repair-16e8e2c916a243e0bccf584bc00464cc/frames/motion.blend --python-exit-code 1 -P tools/render_template_control.py -- .local/runs/character-rebuild-01/trial7/motion.blend .local/runs/character-rebuild-01/control
    .venv/bin/python -m openfigura.web --tasks-dir .local/runs/character-rebuild-01/tasks --port 7881 --review-scene .local/runs/character-rebuild-01/trial7 --compare-frames .local/runs/character-rebuild-01/control

The template trial renders four probes. Render remaining frames from the saved
timeline into trial7 as three-digit PNGs. See trial7/assembly.json for hashes,
trial7/motion-check.json for frame metrics and comparison.mp4 (96 frames, 16 fps).
Compared to trial6, four smoothing iterations reduced peak severe garment faces
68 to 36 but increased flagged frames 60 to 64. Sleeve/trunk proxy flagged 58/96,
hand/suit 96/96 (cuff), pants legs 0/96, jacket/pants 96/96. The checks depend
on evaluated weights. Ground correction only anchors the lowest shoe point.
Rigid head, open neck, suit substitution and self-contact preclude approval.
28 focused tests passed on rerun after one web timeout under render load.

## 2026-12-14 — topology trial rejected for motion

Ran `.venv/bin/openfigura skin-repair .local/runs/2026-12-13-tool-only/repair --root mixamorig:LeftArm --root mixamorig:RightArm` on the original projected rig. Under
.local/runs/2026-12-14-topology, final/ is the post-fill smoothing variant
(c3525f70945b4b8ea24570f42cec49d7), presmooth/ the pre-fill variant (bc5a322d2d5d4ffaabbf5b5eb14bd991).
For each, Blender -b [candidate.blend] -P tools/xiaoman_stress.py -- [dir]
then openfigura studio-control [dir] check. See strain.json and controls.json.
Both have 0 boundary and 0 multi-face edges, 25286 faces removed on candidate,
16664 cap faces, placeholder UVs. Severe peaks raise/walk/squat 0/0/56 and
0/44/50 respectively. Contact proxies flagged 12 and 14 frames. compare.mp4
and presmooth.mp4 show previous baseline left and each candidate right.
No promotion. Sixteen focused tests passed (skin_repair, parity, assistant).

## 2026-12-13 — tool-only review, rejected

Batch .local/runs/2026-12-13-tool-only. Excludes custom eye/sleeve trial
2026-12-13-workbench. On the prior calibrated xiaoman-regen GLB ran
engine.head_roi and refine_texture at defaults (source/provenance.json).
Blender -b [original skin probe] -P src/openfigura/backends/texture_handoff.py
-- [source task] [projected.blend] matched the original base texture and
verified candidate provenance. skin-repair repair --root mixamorig:LeftArm
--root mixamorig:RightArm yielded rejected candidate 69fc967e459f436aa1e96f37c99bf7f3.
tools/xiaoman_stress.py and tools/studio_frames.py generated scene/.
studio-control [scene] check flagged 15 frames. Boundary edges 443 to 4512.
Local controls replace chat. Start with `.venv/bin/python -m openfigura.web --port 7880 --tasks-dir .local/runs/2026-12-13-tool-only/scene/tasks --review-scene .local/runs/2026-12-13-tool-only/scene`.
No shape, collision or visual approval. Original and projected face renders before.png/after.png.

## 2026-12-13 — Xiaoman Studio review

Batch .local/runs/2026-12-13-studio with motion.blend from stress candidate
ffbef09bc256417ba8b96ccd2edfd982. Blender -b [motion.blend] -P tools/studio_frames.py
-- [batch] rendered 3 x 96 fixed-camera previews. Start with
`.venv/bin/python -m openfigura.web --port 7877 --tasks-dir .local/runs/2026-12-13-studio/tasks --review-scene .local/runs/2026-12-13-studio`.
Opt-in chat sends text through local OpenCode to alibaba-cn/qwen3.8-flash.
Browser tested material switching, playback and live BVH check (9 flagged frames).
Separate clay.blend and jelly.blend copies. Review only, no rig acceptance.
pytest tests/test_assistant.py tests/test_web_ui.py tests/test_material_intent.py -q: 12 passed.

## 2026-12-13 — constrained material intent trial

Batch .local/runs/2026-12-13-material. bench.py and retry.py used DashScope
directly with synthetic text only. Three Qwen models agreed across four preset
intents, Ling Air HTTP 400. One request per successful model/mode, different
thinking settings. Blender -b [refined Xiaoman.blend] -P [batch]/verified.py
rendered the shared whole-body presets to clay-verified.png and jelly-verified.png.
No local masks, bounce simulation, engine validation or visual approval.
python -m pytest tests/test_material_intent.py -q passed 9 tests.

## 2026-12-13 — experimental skin-repair rejected

Batch .local/runs/2026-12-13-stress, task review, review/diagnostics/repair-ffbef09bc256417ba8b96ccd2edfd982.
Ran openfigura skin-repair on review with --root mixamorig:LeftArm --root mixamorig:RightArm.
Blender -b --factory-startup --disable-autoexec INPUT -P tools/xiaoman_stress.py -- FRESH_DIR
on wrist candidate and repair candidate. See stress-final.mp4, strain.json and candidate frames/strain.json.
Peak severe triangles by clip 13298/1779/11291 to 0/0/0. Still 3838 open seam edges.
Batch all_contact.py on frames/motion.blend found hand vs trunk/thigh triangle overlaps
on eight frames and leg overlaps on frame 52 (frames/all-contact.json). Dominant weight
regions are proxies. No global collision or visual acceptance. No game export.

## 2026-12-13 — Xiaoman wrist regression

Batch .local/runs/2026-12-13-xiaoman. Used partition.py on cached arrays,
then Blender 5.2.2 -b [skin-strain-audit input] -P refine.py and
-b refined/Xiaoman.blend -P check2.py (paths relative to batch, cwd repo root).
Two 43-edge caps, local weight edits and approximate UV samples. Original
30-degree probes 112/83 severe triangles became 0/0. Reopened timeline
refined/replay.json records zero over 48 frames. See refined/compare.mp4 and
refined/side.png. Case-specific wrist test only. No collision or artistic acceptance.

## 2026-12-13 — head-sculpt partial topology trial

From repo root with external MIT [QuadLoom](https://github.com/AidenZhao/QuadLoom/tree/ffaeb39a502a9037cbced269224f59f90348a63c) in sibling Local/Opensource, run
`/Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup --python-exit-code 1 -P tools/quadloom_head_trial.py -- .local/runs/2026-12-13-quadloom/final`
using a fresh output path on replay. Blender 5.2.2 completed. See baseline.json
(6000 requested, QuadriFlow cancelled, voxel fallback 138132 quads before GLB),
partial.json (152 quads, six open chains), edges_back.png and editable.blend.
Fixed view-specific anchors and upstream loop/bridge operators only. Three isolated
patches, no automatic planning, complete head, rig, animation or visual acceptance.

## 2026-12-12 (later) — Full-Bleed 3D Canvas Local Studio rebuild

- **Full-Bleed 100% WebGL2 3D Canvas Studio** (`src/openfigura/web/static/index.html`,
  `src/openfigura/web/server.py`):
  - Replaced the cramped 3-column form layout with a full-bleed `100vw × 100vh`
    WebGL2 stage behind floating frosted-glass controls: perspective studio
    floor grid (`y = -0.8`), 3 shading modes (`材质 PBR` / `白模 Clay` / `线框`),
    energy-conserving roughness floor (`0.24`) and specular clamp (`1.2`) to
    prevent glossy-eye highlight blowout, 3 backdrops (`亮棚` / `暗棚` / `中性灰`),
    top floating navbar with `OpenFigura STUDIO` logo, top-left single-line
    asset/approval HUD, bottom-left expandable Reference Image PiP, bottom
    visual thumbnail filmstrip dock (`GET /api/tasks/<id>/thumb`), collapsible
    306px right inspector with balanced `当前资产概况` card (honestly reporting
    `外部导入` when a task has no `generate` ledger entry), `+ 新建资产` modal,
    and 1-click `POST /api/tasks/<id>/refine-head` (`head_roi` + `refine_texture`
    when `.svviews/transforms.json` exists, returning HTTP 422 honestly when absent).
  - Verified live in headless/webview Chromium at `1440×860` on
    `http://127.0.0.1:7865/` against `C:\openfigura\work\win-run-2026-10-19`
    (`head-sculpt-seed44/artifacts/model.glb`, 990,366 tris) in both PBR and
    Clay modes with 0 console errors and 0 failed network requests; updated
    `assets/showcase-studio-ui.jpg`.
  - **Verification**: `PYTHONPATH=src python -m pytest tests/test_web_ui.py
    tests/test_catalog.py tests/test_parity.py tests/test_backend_conformance.py
    tests/test_new_backends.py -q` (40 passed).

## 2026-12-12 — HiDPI PBR WebGL2 viewport upgrade & Hunyuan3D-2/2.1 backend adapter

- **Local Web Studio viewport upgraded to full glTF 2.0 PBR + HiDPI**
  (`src/openfigura/web/static/index.html`):
  - Added `devicePixelRatio` HiDPI canvas scaling (up to 2.5x), 8x
    anisotropic texture filtering, sRGB→Linear decode, GGX specular + 3-point
    studio lighting + hemisphere IBL + ACES Filmic tone mapping, support for
    `metallicRoughnessTexture` and screen-space `normalTexture` TBN, right-click
    / Shift+drag panning, and a 1-click `头部特写` camera button.
  - Moved the `visual_approval` pill into a non-overlapping bottom flex bar so
    it never covers the character's head or hair.
  - Verified live on `http://127.0.0.1:7865/` against `xiaoman-mia`
    (`model-autorig.glb`, 955,004 tris): skin/hair/fabric shading is crisp and
    HiDPI; the remaining white-eye defect is confirmed to be baked into the
    source `pixal3d` BaseColor atlas (matching `docs/2026-10-09-face-reconstruction-research.md`),
    not a viewport bug.
- **Hunyuan3D-2 / 2.1 backend adapter** (`src/openfigura/backends/hunyuan3d.py`,
  `hunyuan3d_worker.py`): optional env-discovered (`OPENFIGURA_HUNYUAN3D_HOME` +
  `OPENFIGURA_HUNYUAN3D_PYTHON`) CUDA backend supporting decoupled shape
  generation + multi-view PBR texture paint (`paint=True`), with honest
  Tencent Hunyuan3D Community License notice in `capabilities().notes`.
- **Verification**: `PYTHONPATH=src python -m pytest tests/test_web_ui.py
  tests/test_backend_conformance.py tests/test_new_backends.py tests/test_parity.py -q`
  all green (22 registered backends pass conformance).

## 2026-12-11 (later) — 5 open-source backends wired (Manifold, Instant Meshes, gltfpack, TripoSG, Hi3DGen) + Backend Conformance Suite

- **3D Printing (`manifold` backend + `print-prep` / `figura_print_prep`)**:
  added `src/openfigura/backends/manifold_ops.py` and isolated worker
  `src/openfigura/backends/manifold_worker.py` (Apache-2.0 `manifold3d`,
  discovered via `OPENFIGURA_MANIFOLD_PYTHON`). Supports `watertight` solid
  cleanup (validated via `check_printability`) and `split` planar cut-to-parts
  emitting per-part GLBs, hashes, mm dimensions, and assembly notes.
- **Game Pipeline (`gltfpack` + `instant-meshes`)**:
  - Added `src/openfigura/backends/gltfpack.py` and `pack` / `figura_pack`
    (MIT `gltfpack`, `OPENFIGURA_GLTFPACK_BIN` or `PATH`) with conservative
    defaults (`-noq -kn -km -ke`) and a built-in topology-regression guard that
    rejects non-manifold or duplicate-face increases unless
    `allow_topology_regression=True` is passed explicitly.
  - Added `src/openfigura/backends/instant_meshes.py` (BSD-3-Clause
    `OPENFIGURA_INSTANT_MESHES_BIN`) with a pure-stdlib GLB↔OBJ bridge,
    accessible via `mesh --operation retopo --backend instant-meshes` (and
    compatible with `--use-case` polycount presets).
- **Multi-backend Image-to-3D (`triposg` & `hi3dgen`)**:
  - Added `src/openfigura/backends/triposg.py` (MIT, `OPENFIGURA_TRIPOSG_HOME`
    + `OPENFIGURA_TRIPOSG_PYTHON`) and `src/openfigura/backends/hi3dgen.py` +
    `hi3dgen_worker.py` (MIT, `OPENFIGURA_HI3DGEN_HOME` +
    `OPENFIGURA_HI3DGEN_PYTHON`, persisting `model_normal.png` in
    `intermediate_hashes`). Both report `geometry_only: true` and `facing: +Y`
    honestly. Live GPU inference runs remain pending user runtime/weight
    installation on the RTX box (no weights or binaries committed).
- **Frontends & Conformance**:
  - All 39 CLI and 39 MCP verbs stay 1:1 mirrored; `execute()` and Local Web
    Studio (`openfigura-ui`) expose all 5 new backends (dynamic generator
    selector, Instant Meshes retopo option, gltfpack panel, Manifold
    watertight/split controls).
  - Added `tests/test_backend_conformance.py` (v0.3 Backend Conformance Suite)
    and `tests/test_new_backends.py`.
- **Verification**: `PYTHONPATH=src python -m pytest tests -q --tb=short` →
  **691 passed, 5 skipped, 0 failed** in 41.03 s; `python -m openfigura.cli
  backends` exited 0 and honestly reported all 5 unconfigured runtimes as
  `available: false` with exact env-var setup reasons.

## 2026-12-11 — engine modularization, parity & cache isolation, unified GLB I/O, local Web Studio UI

- **P0 fixes & CLI/MCP/`execute` parity**:
  - Added missing `fbx_preset` (`export`), `use_case` (`mesh`), and `regions`
    (`animate`) to `_EXEC_STEPS`, and wired `print_check`, `score`, `evaluate`,
    and `compare` into durable `execute()`.
  - Fixed `mcp_server.figura_backends()` to return `caps.notes` (matching
    `cli._probe()`), exposed `matte`/`atlas`/`max_tokens`/`timeout_s` on both
    CLI and MCP `generate`, declared `facing: +Y` / `render_facing_deg: 180`
    in `Pixal3DBackend.capabilities().notes`, added maturity tags
    (`[core]`/`[experimental]`/`[nc-gated]`) to all 37 MCP tools, updated
    outdated `print-check` CLI help, removed hardcoded Desktop fallback in
    `UnimateBackend.paths()`, and hardened temp config cleanup in
    `BlenderBackend.render_views()`.
- **Shared GLB binary I/O**: extracted pure-stdlib `src/openfigura/core/glb_io.py`
  with fast tightly-packed `struct.iter_unpack` / `array` decoding and
  consolidated `core/inspect.py`, `core/printability.py`, `core/glb_faces.py`,
  and `core/texture_stats.py` onto it.
- **Modular engine & domain-scoped cache identity**: split the 2,220-line
  `core/engine.py` into domain modules under `src/openfigura/core/ops/`
  (`common`, `generate`, `inspection`, `delivery`, `mesh`, `rigging`, `face`,
  `execution`) with `core/engine.py` preserved as a compatibility facade.
  `_backend_version()` now hashes each backend's own domain op module instead
  of the monolithic engine, preventing edits in one domain (e.g. `delivery.py`)
  from invalidating unrelated cached generation/animation stages.
- **Ledger schema v1, SQLite v2 cache index, cross-task catalog**:
  `provenance.json` now writes `schema_version: 1`; `Workflow` auto-migrates
  v1 SQLite databases to v2 with an indexed `(cache_key, status)` column;
  added `src/openfigura/core/catalog.py` for task listing and verified
  cross-task generation cache lookup.
- **Local Web Studio frontend (`openfigura-ui` / `python -m openfigura.web`)**:
  added a stdlib-only localhost HTTP server (`src/openfigura/web/server.py`)
  and 100% offline zero-CDN WebGL2 studio UI (`src/openfigura/web/static/index.html`)
  calling the exact same `core/engine.py` verbs (image upload + preflight,
  dry-run & async generate jobs, offline GLB 3D viewport, 4-view gallery,
  candidate compare, Game/Mesh presets, 3D Print check, explicit human review,
  multi-format export, publish, and provenance ledger viewer).
- **Docs & CI**: updated `docs/product.md` (dual-surface positioning: agent
  MCP/CLI + non-agent Local Web Studio), `ROADMAP.md`, added
  `docs/opensource-ecosystem-roadmap.md`, and added `.github/workflows/ci.yml`
  (full pytest suite on `ubuntu-latest` and `windows-latest`).
- **Verification**: `PYTHONPATH=src python -m pytest tests -q --tb=short` →
  **664 passed, 5 skipped, 0 failed** in 38.78 s (11 new tests across
  `tests/test_parity.py`, `tests/test_catalog.py`, `tests/test_web_ui.py`),
  plus `python -m openfigura.cli backends` and `python -m openfigura.web --help`
  exited 0.

## 2026-10-30 Blender Skills research and OpenFigura alignment

- Reviewed `arjun988/blender-skills` at commit
  `8f778d2405a214b508d4c7d80742be8e43acdd52` (MIT). It is a 94-skill/175-reference
  workflow pack that routes requests to BlenderMCP; it does not replace geometry,
  skinning, motion or collision algorithms. Full clone remains in
  `~/Desktop/Local/Opensource/blender-skills`; no upstream code or addon copied.
- Compared its director, reference-match, optimization, rigging, collision,
  export and QA patterns with OpenFigura's engine/CLI/MCP/ledger. Added a compact
  director route and QA evidence rules to `skills/openfigura/SKILL.md`; OpenFigura
  engine remains authoritative and `visual_approval` remains human-only.
- Added `docs/2026-10-30-blender-skills-research.md`. No model, weight, addon or
  external Blender session was run; this is a design alignment, not a quality pass.

## 2026-10-30 RuiC-PoseAtlas research

- Reviewed and sparsely cloned `HRuiCcc/RuiC-PoseAtlas` at
  `cc1f0b72575a88272f31ac75edf49fbc94902dc9` into `~/Desktop/Local/Opensource`.
  Current README describes pose, costume and face atlases: 288 pose sets/1,439
  line-art views, 1,407 clothing sets and 1,499 AI portraits.
- The useful OpenFigura idea is an input reference catalog: explicit pose/face/
  costume slots, source/hash/license metadata, and candidate comparison before
  generation. It is not a geometry, texture, rig or motion backend.
- The repo MIT license explicitly excludes image/data/name assets. No images or
  original records were copied into OpenFigura; only design research was added in
  `docs/2026-10-30-ruic-poseatlas-research.md`.

## 2026-10-30 Customuse Smart Mesh research

- Review of the attached screenshot and current Customuse pages identifies the
  relevant feature as Smart Mesh AI / Adaptive Character Clothing: geometry-aware
  garment fitting across body shapes with simulation controls. It is a hosted
  beta workflow, not an open-weight model or public Blender implementation.
- The transferable product idea is a separate garment-fitting stage between body
  generation and skin/motion QA. Proposed contract:
  `body + garment + rest rig → garment fit → skin/contact probe → motion gate → export`.
- No Customuse login, upload, plugin installation, or closed-source copying was
  performed. No garment-fit backend has been implemented; report and limits are
  in `docs/2026-10-30-customuse-smart-mesh-research.md`.

## 2026-10-30 Disney Generative Motion Rig research

- Fast-forwarded OpenFigura main from `874f74b` to `c3758bb`; protected user
  `golden/cases/*/candidates/` remained untracked and untouched.
- Official Disney Research page confirms the 2026 Generative Motion Rig is a
  proprietary Blender plugin with sparse handles/poses, local windows, noise
  sampling and motion editing. The public page exposes paper/video only; no
  plugin source, weights or installer was found. Its copyright notice restricts
  redistribution without permission.
- Cloned fixed commits into `~/Desktop/Local/Opensource`: Kimodo Motion,
  UniMate-B3D, Rigger, Open Mocap and HY-Motion `motion_gen`. Compared README,
  requirements and licenses. UniMate-B3D is the best UX reference; Kimodo is
  the strongest Apple MPS candidate; Rigger is the strongest rig/skin/retarget
  candidate. No external weights were installed and no code was copied into
  OpenFigura in this research step.
- Full local verification from the new upstream state remains available; this
  research does not claim motion quality or collision safety. See
  `docs/2026-10-30-generative-motion-rig-research.md`.

## 2026-10-21 (later) — engine FBX presets, motion on the full-body rig, texture refinement

- **(a) Engine FBX exports of the published seed 44** (same GLB sha
  `bda09c0b…`, four destinations `delivery-seed44-fbx-<preset>`):
  `blender` 12 s / `godot` 8 s / `unity` 7 s / `unreal` 7 s, all exit 0.
  Manifests record the resolved axes and verification status: blender
  (-Z/Y, no bake, round-trip verified), godot (-Z/Y, bake, import verified),
  unity (-Z/Y, bake, convention-only), unreal (X/Z, bake, convention-only).
  Converted FBX hashes differ per preset as expected.
- **(b) MIA on seed 44 fails honestly — it is a bust with no limbs.** The
  continuity gate reports wrist/knee gaps 4.2–8.4% (threshold 3%):
  LeftForeArm→LeftHand 0.04241, LeftUpLeg→LeftLeg 0.04233,
  RightArm→RightForeArm 0.0835, RightForeArm→RightHand 0.05459,
  RightUpLeg→RightLeg 0.02402. No rig was produced. Fallback: re-rigged the
  full-body xiaoman with MIA (pass, 52 joints, sha `69ccf5e0…`) and delivered
  a turn motion: `An object turns around.`, 3 reps, explicit hands-vs-torso
  regions, **602 s, 3/3 gate pass**, output sha `b21132d7…` (byte-identical to
  the earlier turn on the same rig — deterministic).
- **(c) Texture refinement on seed 44**: `refine-texture --views
  head-sculpt-c/artifacts/model.svviews --strength 1.0` ran in 8.51 s,
  produced `model-refined.glb` sha `2728afab…`, **geometry unchanged** and
  non-baseColor buffers identical, 24.7% of the atlas with trust > 0.5.
  Before/after compare: dark_fraction 0.02004 → 0.02064, near-white
  0.0816 → 0.0959, mean RGB 158.7/138.4/131.0 → 163.9/145.7/138.2 — a subtle
  brightening, not a new asset. Hands: seed 44 has none (bust); the full-body
  xiaoman's hands remain limited by source geometry (no topology repair).
  The refined candidate is unreviewed (`visual_approval` pending).
- Evidence: `C:\openfigura\work\win-run-2026-10-19\` (fbx destinations,
  `xiaoman-mia-motion`, `head-sculpt-seed44/compare/front.png`).

## 2026-10-21 — human approval recorded; seed 44 published

- The human explicitly approved seed 44 with a named reviewer. Recorded:
  `openfigura review ... --verdict approved --reviewer "Reynold Hu" --note
  "seed 44 chosen after four-way compare (dark_fraction 2.004%)"`.
  `review.json` pins the verdict to artifact sha
  `bda09c0b5177daa0532fe64e70a4e1db155953691bb7b49c0aa02381f48c4e0a`.
  This is the only approval recorded; the agent did not infer one.
- `openfigura publish ... --dest delivery-seed44` succeeded. The delivery
  contains the GLB, four renders, `inspect.json`, `provenance.json`,
  `review.json` and `export-manifest.json`; the manifest carries
  `approval.status = approved` (reviewer Reynold Hu) and
  `published.state = published` with the review sha.
- Ledger for `head-sculpt-seed44` now has 7 entries ending
  `review(approved)` → `export` → `publish`. Published manifests are
  immutable by contract (a second publish to the same dest refuses).
- Evidence: `C:\openfigura\work\win-run-2026-10-19\head-sculpt-seed44\` and
  `...\delivery-seed44\`.

## 2026-10-19 (late) — four-seed compare explains the pale-brow difference

- Generated seeds 44 and 45 for the same head-sculpt input (pixal3d):
  seed 44 **exit 0, 302.04 s**, sha
  `bda09c0b5177daa0532fe64e70a4e1db155953691bb7b49c0aa02381f48c4e0a`,
  990,366 triangles; seed 45 **exit 0, 281.16 s**, sha
  `b4a812c70f4181ce3be48d59abaaf06617de1d847fdec5b7369e99859f8baa80`,
  975,280 triangles. Both copied into the seed-42 task and rendered with the
  same camera, then `compare --artifacts model.glb,model-seed43.glb,
  model-seed44.glb,model-seed45.glb --views front`.
- The observation (left dark, right white brows/eyes) is **seed-level
  texture variance, not a colour/material/render bug**. Material factors are
  identical (metallic 1.0, roughness 1.0), same camera/lights, and the new
  atlas proxy shows:
  | candidate | triangles | dark_fraction | near_white_fraction |
  |---|---|---|---|
  | seed 42 | 999,678 | 0.00637 | 0.152 |
  | seed 43 | 952,172 | 0.00012 | 0.177 |
  | seed 44 | 990,366 | 0.02004 | 0.082 |
  | seed 45 | 975,280 | 0.00008 | 0.356 |
  Seed 43/45 essentially contain no dark brow/iris pigment; seed 44 has the
  most, seed 42 is in between and renders natural dark brows. The 4-way
  `compare/front.png` shows the same ordering.
- `compare` now carries the atlas statistics per candidate (`texture` block:
  status/sha/size/mean_rgb/dark_fraction/near_white_fraction), labelled a
  proxy — not a quality verdict. Tests: 653 passed, 5 skipped, 0 failed.
- `visual_approval` remains **pending** for every candidate. No verdict was
  recorded by the agent; review/publish require the human's explicit
  `review --verdict approved|rejected --reviewer <name>`.

## 2026-10-19 (night) — candidate compare demonstrated on two real seeds

- Generated a second candidate for the same head-sculpt input: seed 43,
  pixal3d, **exit 0, 312 s**, output sha
  `d7fa19bfaea8d8d051f2aae56d9869d2e92cf8f52f45f5457775f44bf696a534`,
  952,172 triangles, UV present, inspect ok.
- Copied it into the seed-42 task as `model-seed43.glb`, rendered it with the
  same camera (`render --artifact model-seed43.glb --samples 32 --facing 180`,
  15.95 s), then ran
  `openfigura compare ... --artifacts model.glb,model-seed43.glb --views front,side`.
  Result: `compare.json` with both SHA-256/byte/inspection rows and
  **`compare/front.png` + `compare/side.png` composed** (Pillow available).
  The front composite shows the two seeds side by side on the same grey
  background; visible differences are brow colour/shape and face width.
  `visual_approval` stays pending — the composite is material for the human,
  not a verdict.
- Evidence: `C:\openfigura\work\win-run-2026-10-19\head-sculpt\compare\`
  and the task ledger (`compare` entry).

## 2026-10-19 (evening) — delivery manifest, human review/publish gate, candidate compare

- `export` now writes an enriched `export-manifest.json` (backward compatible):
  `schema_version`, tool/version, `created_utc`, `source_sha256`, an
  `inspection` summary, `approval` read from the ledger (never inferred) and a
  `ledger` summary. Real export of `win-run-2026-10-19/head-sculpt` shows
  `approval.status = pending`, 999,678 triangles, sha `1321735b…`.
- New engine verbs, mirrored in CLI and MCP:
  - `review` / `figura_review`: records an explicit human verdict
    (`approved|rejected`) with a required reviewer name, pinned to the artifact
    SHA-256; refuses to overwrite an existing review.
  - `publish` / `figura_publish`: requires a recorded **approved** review with a
    matching SHA-256; refuses to overwrite an existing delivery; the manifest
    gains `published` (state/utc/reviewer/review sha) and `review.json` ships
    with the delivery. Verified: `publish` on an unreviewed task fails with
    "publish requires a recorded human review" — the agent did not self-approve.
  - `compare` / `figura_compare`: compares two or more candidate GLBs
    structurally (SHA-256, bytes, inspection fields) into `compare.json`; when
    Pillow and matching renders exist it also writes `compare/<view>.png`
    side-by-side composites.
- Tests: 4 new (manifest fields; review validation; publish approval/immutability;
  compare candidates). Full suite on this box: **651 passed, 5 skipped, 0 failed**
  (`.local/runs/2026-10-19-pull/pytest-manifest-review-compare.txt`).
- Docs updated: `docs/usage.md` (Review, publish, compare), the agent skill, and
  the 2026-10-19 survey.
- REA continuation: `analyze_web_bundle` against a live Meshy CDP page exhausted
  the REA MCP server's ~4 GB JS heap and the process exited 134; recorded, not
  retried (server offline for the session). Tripo remains Cloudflare-blocked.
  Meshy's earlier capture route stays the only Meshy data (9/143 scripts,
  0 routes — inconclusive).

## 2026-10-19 (later) — real generation on the updated stack; aigccat/IDE survey; REA on Tripo/Meshy

- Real generation, task `C:\openfigura\work\win-run-2026-10-19\head-sculpt`
  (golden head-sculpt input, pixal3d, seed 42, RTX 4060): **exit 0, 328 s**,
  output sha `1321735b80928177bcdc2af5750d86a2ffc51f1f0b4614c4a02dec086da207ca`,
  999,678 triangles, UV present, inspect ok. Render pass (22 s); the front view
  shows a clean stylised male bust (eyes/brows/nose/lips readable, no structural
  tear). `score --profile default`: needs_work / **72** (structure 78,
  printability 38, input 90, evidence 90, delivery 20); `evaluate` wrote its
  JSON/markdown report. Evidence: `.local/runs/2026-10-19-pull/`.
- Public survey written to `docs/2026-10-19-3d-ide-and-aigccat-survey.md`:
  - **aigccat** (Apache-2.0, self-hosted): Rust/axum + MinIO + Blender 5.2 in a
    container + OpenCode bridge + MCP 17 tools; 11-tool workbench, asset graph,
    latest/approved/published versions, append-only history, cost ledger,
    Unity/Godot packs. Design ideas worth adopting: delivery manifest, explicit
    approval/publish state, candidate batches, budget cap, side-by-side render
    comparison. Explicitly **not** adopted: its Studio web-session runner
    (paid-account browser login crosses a credential/ToS boundary) or its stack.
  - Landscape: cloud workspaces (Tripo Studio, Meshy 7, Rodin/Hyper3D, Hitem3D,
    3D AI Studio, CSM, Kaedim, Alpha3D, Sloyd), DCC plugins (Meshy for Blender
    4.2.6+/Unity/Unreal, Tripo Blender), local node IDE (ComfyUI 0.22.2 with
    Meshy/Tripo/Hunyuan3D/Rodin nodes), self-hosted pipeline (aigccat). None is
    a local, agent-callable, provenance-ledgered tool layer — our lane.
- REA deep-dive attempts, recorded honestly:
  - **Tripo**: headless capture hit **Cloudflare Turnstile**; only challenge
    endpoints retained, no app bundle (evidence `ev_5983bc69…`). No bypass.
  - **Meshy**: public Next.js app captured (328 events, 231 script events; 143
    bodies declared) but only **9 JS files (773,748 bytes)** had usable bytes;
    static analysis found 0 routes/endpoints → **partial/inconclusive**
    (`ev_d36fb95e…` capture, `ev_19d149e4…` export, `ev_c4d5b4c7…` analysis).
  - Actionable mechanism evidence stays with the public API schemas in the
    2026-10-18 survey.

## 2026-10-19 — pulled generate dry-run + MCP smoke; fixed the smoke test on Windows

- `git pull --ff-only` adopted 874f74b with **no conflicts** (local was 0 ahead,
  1 behind). The update adds `generate --dry-run` / `figura_generate(dry_run=true)`
  and an MCP stdio smoke test plus CI workflow.
- Dry-run verified on this box, task `win-run-2026-10-18/xiaoman`, backend
  pixal3d: exit 0, 0.0 s, `writes: []`, **provenance.json mtime unchanged**,
  plan status `planned`, budget credits 0 and the uncalibrated wall-time note.
  No backend process, ledger entry or artifact was created.
- The new `tests/test_mcp_smoke.py` failed on Windows: it used
  `selectors.DefaultSelector` on a subprocess pipe, which `SelectSelector`
  cannot wait on (the test timed out). Replaced with a reader thread + queue
  and forced UTF-8 stdio for the JSON-RPC child; timeout now terminates the
  child before reading stderr. Test passes here (0.93 s). Full suite on this
  box: **647 passed, 5 skipped, 0 failed** in 111.39 s
  (`.local/runs/2026-10-19-pull/pytest.txt`).

## 2026-10-18 (later) — REA ComfyUI shell analysis completed; correction to the survey note

- The entry below recorded the REA ASAR run as partial while it was still
  processing 11,702 files. It finished (exit 0, 850 MB JSON). Correction:
  the graph is complete, not partial.
- Evidence `ev_02cb7e8ae0bc3269b40d364ae37bffd57da7f35ea688796670bfbdf8df0f6f59`,
  ASAR sha256 `cb2df44985f585f49fde37f678a13b9747073092cab405ff8516a8aea0609e11`:
  **11,702 relevant files, 6,754 parsed JS, 3,775,903 AST nodes, 92 modules,
  2 parse failures, 44,811 graph nodes / 48,415 edges, 0 unknowns**. Electron
  shell: 1 browser window, 3 contextBridge APIs, 141 IPC operations (68 main
  handlers, 67 renderer transmissions), 4 unpaired literal renderer
  transmissions, 0 sender-validation observations. The desktop app is a thin
  shell around the Python ComfyUI server, so mechanism evidence stays with the
  bundled Python API-node schemas (already recorded in the survey doc, now
  updated from "partial" to the completed figures).
- Limitations: declared integrity contradicts observed bytes for three
  packaged native binaries (`sentry-cli.exe`, `winpty-agent.exe`,
  `OpenConsole.exe`); those bytes are untrusted. REA doctor is still unhealthy
  here (Node 22.18.0 < 22.19; Hopper absent on Windows; the MCP JS provider
  errored once with `unknown_budget`, while the 6.7.0 CLI completed).
- Output: `.local/runs/2026-10-18-newstack/comfyui-asar.json` (850 MB, UTF-16).

## 2026-10-18 — print-check unit convention; presets/face rubric exercised; public 3D-mechanism survey

- `print-check` / `score` / `evaluate` gained `unit_scale_mm` (mm per scene
  unit, default 1000 = metres), so a metre-scale GLB can be checked at an
  intended print scale instead of being reported as a 1.6 m object against a
  220 mm bed. The report always records the assumed `unit_scale_mm`. Verified
  on the delivered walk clip: default reports 448 x 1596 x 331 mm (does not
  fit); `unit_scale_mm=100` reports **44.8 x 159.6 x 33.1 mm, fits=True**.
  Test `test_unit_scale_mm_changes_size_and_fit`; suite **642 passed,
  5 skipped, 0 failed** (`.local/runs/2026-10-18-newstack/pytest-unit-scale.txt`).
- New-stack capabilities exercised on the re-run task:
  - `presets`: game 20000, animation 50000 (cites the published Tripo
    P1.0/P2.0 <=50k budget), print null (no implicit decimation), vr_ar
    20000, product_display 80000, general null.
  - face rubric `docs/2026-10-17-face-quality-rubric.md`: five dimensions
    x 20 = 100; delivery line 80 with no dimension <10; print doubles E; the
    agent may prepare material but cannot self-approve.
  - `score --params {"face":true}` on the source model: needs_work / 49;
    face metrics unavailable here because mediapipe is not installed for this
    Python (reported, not guessed).
- REA updated on this machine from 6.4.0 to **6.7.0** (`npm i -g
  rea-agents@latest`). `rea doctor` reports the environment unhealthy:
  Node 22.18.0 is below the required 22.19, Hopper is absent (macOS-only
  engine), and the MCP JavaScript provider failed with an internal
  `unknown_budget` schema error. The new CLI
  `analyze-javascript-application` ran on the ComfyUI Electron shell but is
  **partial**: the ASAR holds 11,702 JavaScript artifacts and the run was
  still processing bundled node_modules at survey time (progress log kept).
  The MCP-side failure and the partial run are recorded as the observed
  state, not worked around.
- Public mechanism survey written to
  `docs/2026-10-18-3d-product-mechanism-survey.md`, sourced from public docs
  and the API schemas shipped with local **ComfyUI 0.22.2** (Meshy, Tripo,
  Hunyuan3D, Rodin nodes):
  - Meshy: preview→refine, text/image/multi-image→model, rig, animate,
    texture; topology quad|triangle, polycount 100–300000, symmetry
    auto|on|off, pose mode, PBR map outputs.
  - Tripo: model versions to **v3.1-20260211**; chain text/image/multiview →
    texture → refine → **prerigcheck → rig → retarget** → stylize → convert;
    topology bip|quad; skeleton mixamo|tripo; **FBX presets blender|mixamo|
    3dsmax**; animation presets idle/walk/run/jump/turn/slash/... plus
    quadruped/hexapod/octopod; convert to GLTF/USDZ/FBX/OBJ/STL/3MF.
  - Hunyuan3D: models 3.0/3.1, face count 3000–1500000, PBR; separate
    Model-to-UV, 3D Part, Texture Edit and Smart Topology tasks; multi-view
    (back/left/right) input.
  - Hi3D (public claims only): text/image/sketch/multi-view, automatic
    printable part splitting, reliefs, "2048^3 voxel" vendor claim.
  - ComfyUI local: Load3D supports gltf/glb/obj/fbx/stl/spz/splat/ply/ksplat;
    Preview3D, SaveGLB, Stable3D novel-view conditioning.
- Design implications recorded in the survey (our own implementation, no
  vendor code, no parity claim): explicit topology choice, symmetry mode as
  a control, a separate pre-rig check before rig/animate, engine FBX presets,
  and part/UV/smart-topology as separate verbs.

## 2026-10-18 — pulled the evaluation update; clean re-run reproduces identical rig/motion hashes

- Adopted origin/main 2cc369e (print-check, score, evaluate, preflight symmetry,
  80-point face rubric, export presets, external validators). The local pre-update
  run artifacts were removed at the owner's request (8.8 GB task outputs and the
  `.local/runs` records); git history and past PROGRESS entries were not rewritten.
  External runtimes (MIA, UniMate, weights, Blender 4.0.2) were kept as installed
  stack, not run outputs.
- New-stack Windows portability: three new tests failed here for two reasons and
  were fixed test-side, no product change: evaluation-report reads used the locale
  codec (`read_text()` -> cp1252 mojibake on the em-dash heading; now
  `encoding="utf-8"`), and the wall-thickness fake set the runtime to a shebang
  script where the contract wants a Python interpreter that receives
  (worker, config) — the test now points at `sys.executable` and monkeypatches
  WORKER. Full suite on this box: **641 passed, 5 skipped, 0 failed** in 62.39 s
  (`.local/runs/2026-10-18-newstack/pytest-newstack.txt`).
- Clean re-run on the new stack, fresh root `C:\openfigura\work\win-run-2026-10-18`:
  preflight ok (no-alpha warning; symmetry unavailable without alpha), MIA autorig
  pass (41 s, sha `69ccf5e0…`), UniMate walk delivered (602 s, 3 reps, gate pass,
  sha `20dbdfe7…`). Both hashes are byte-identical to the 2026-10-16 run on the
  older tree, recorded here as reproducibility evidence, not a fresh quality claim.
- New verbs exercised on the delivered clip, all real outputs:
  - `score --profile print`: verdict needs_work, overall 42 (structure 70,
    printability 30, input 90, evidence 15, delivery 20); human review pending.
  - `print-check`: 204 duplicate faces by welded vertex indices; skinned asset
    checked in rest geometry only; does **not** fit 220x220x250 mm because the GLB
    is in metre units (reports 448 x 1596 x 331 mm) — a unit/scale observation,
    not a crash, and not a print acceptance.
  - `evaluate`: wrote model-motion-evaluation-report.md/.json; external validators
    skipped; human_handoff pending.
- Evidence: `.local/runs/2026-10-18-newstack/` (preflight, autorig, animate,
  score, print-check, evaluate logs). `visual_approval` remains pending everywhere.
## 2026-10-17 — generate --dry-run plan preview

- `openfigura generate --dry-run` and `figura_generate(dry_run=true)` return
  a read-only plan: preflight verdict/image info, the conditional matte step
  (input alpha + `matte` param), generation step with backend availability,
  hardware, notes and params, credits=0, and honest "wall time uncalibrated".
  No backend process, no ledger entry, no artifacts are written.
- Would-refuse (preflight errors without `force`) and unavailable backends
  are reported in the plan instead of raised or silently treated as success.
- 4 new tests cover no-write/no-run, conditional matte prediction, unavailable
  backends, preflight refusal/force and CLI parity.
- MCP smoke test: spawns `python -m openfigura.mcp_server` over stdio,
  sends initialize/notifications/initialized/tools-list, and asserts 34 tools,
  including the `figura_generate.dry_run` boolean schema. CI workflow
  `.github/workflows/mcp-smoke.yml` installs `.[dev]` and runs just this test.

## 2026-10-17 — external validators wired into evaluate; human-handoff report

- Added `evaluate` / `figura_evaluate` (`core/evaluation.py`): runs the
  readiness scorecard, then two optional external checks — Khronos
  glTF-Validator (Apache-2.0, external Node via
  OPENFIGURA_GLTF_VALIDATOR_MODULE) and trimesh (MIT, external Python via
  OPENFIGURA_TRIMESH_PYTHON) — and writes `evaluation.json` plus a
  human-readable `evaluation-report.md` with sub-scores, topology/orientation,
  input preflight, external findings, evidence coverage and a pending human
  checklist. Missing runtimes stay `unavailable`; trimesh is skipped above
  300k triangles (OPENFIGURA_TRIMESH_MAX_FACES) so the report cannot hang.
- Real runs (`.local/runs/2026-10-17-evaluate/`, runtimes installed under
  `.local/runtimes/`): glTF-Validator 2.0.0-dev.3.10 reported 0 errors on
  closed-ico, bunny, scifi and silver-scarf (icosphere/bunny 1 info each).
  trimesh 5.1.1 + networkx: icosphere watertight True (205→162 welded verts,
  1 component, Euler 2), bunny False (5 components); scifi 958,816 and
  silver-scarf 988,564 triangles were skipped by the face budget. Report wall
  times: 0.23 s / 0.41 s for the two validated cases; ~2.7 s for skipped.
- First trimesh run exposed two real issues: `split` needs a graph engine
  (networkx added to the optional runtime, not the project) and raw glTF seam
  splits made a closed icosphere look non-watertight (fixed by exact-position
  welding before topology checks). The 1M-face timeout is now prevented by
  the budget guard.
- Docs: evaluation-systems survey now records adoption status and real
  results; usage/skill/ROADMAP/inventory updated. 8 new tests (evaluation +
  external plumbing); full suite **646 passed**.

## 2026-10-17 — readiness scorecard and evaluation-system survey

- Added `score` / `figura_score` (`core/scorecard.py`): deterministic 0-100
  readiness score over structure, evidence, input, printability and delivery,
  with weights for `default` and `print` profiles. It writes
  `<task>/scorecard.json` and a ledger `score` entry; `human_review` is always
  pending and aesthetics are explicitly out of scope. CPU-only, no new
  dependencies.
- Real-asset smoke run (`.local/runs/2026-10-17-scorecard/`): closed icosphere
  59 (structure/printability 100, evidence 0), bunny 56 (printability 88),
  scifi 34 (structure 70, printability 30), silver-scarf refined task 53
  (input 90, evidence 30). Numbers are trends, not quality verdicts.
- Survey of open-source evaluation/validation projects
  (`docs/2026-10-17-evaluation-systems.md`): adopt concepts from glTF
  Validator/Asset Guidelines, Blender 3D Print Toolbox and trimesh/Open3D;
  all current checks stay stdlib. PyMeshLab is GPL-3.0 and stays an external
  process; pyiqa is PolyForm Noncommercial and is rejected. glTF-Validator
  (Apache-2.0), trimesh (MIT), scikit-image/imagehash (BSD) and LPIPS/CLIP
  are documented as optional future lanes.
- 8 new scorecard tests; full suite 638 passed.

## 2026-10-17 — face ROI refinement A/B and the texel-density audit

- Built a fresh silver-scarf task from the accepted generation inputs and ran
  the existing chain: `face-landmarks` on the calibrated 1022x1022 view,
  `face-mask`, then `refine-texture` with the face ROI (atlas trust >0.5 =
  1.67%). Both artifacts were rendered with `--facing 180` at the same camera.
  The first render used the wrong facing and was discarded as evidence.
- A/B (`.local/runs/2026-10-17-face-ab/`): reference face is 99x117 px; the
  refined head crop changed 4.78% (front) and 3.55% (3/4) of pixels above the
  diff threshold, concentrated on the face. `face-ab-front.png` shows visibly
  sharper eyes, nose and mouth with no obvious seam. Human scoring is pending.
- Texel-density audit (`texel_audit.py`): silver-scarf head/body ratio 1.004
  (11.15 vs 11.16 texels/cm), xiaoman-regen 1.012 (13.37 vs 13.24); head UV
  area matches 3D area within 0.2 points. At 2048 the face is not UV-starved,
  so the 99 px reference is the limiting factor. Decision: no 4K or second
  material yet; trigger is a >=200 px face with texture score <=12.
- Docs: `docs/2026-10-17-face-texel-audit.md`; rubric §4 and ROADMAP face
  track updated. No source code changed by this entry.

## 2026-10-17 — face-aware preflight and the 80-point face rubric

- Added optional `preflight --face` / `figura_preflight(face=True)` backed by
  `core/face_metrics.py`: MediaPipe FaceLandmarker gives a face bbox,
  face-pixel fraction and `estimated_face_px_at_1024`, plus a border-crop
  check. Off by default because model load costs ~5 s; missing mediapipe,
  Pillow/NumPy or the model reports `unavailable`; decoded-but-undetected
  returns `no_face` without a warning. Six new tests; full suite 630 passed.
- Baseline measured on the golden inputs (`.local/runs/2026-10-17-face-baseline/`):
  `head-sculpt` 431.6 px at 1024 (755 px face short side), `silver-scarf`
  100.3 px (244.5 px); the stylized/helmet/profile/prop cases return
  `no_face` — a real limitation of the realistic-face detector, recorded
  rather than patched with a guessed box.
- Wrote `docs/2026-10-17-face-quality-rubric.md`: five dimensions scored
  0–20 (proportion, layout, detail, texture, usability), 80 = deliverable
  with no dimension below 10, blind A/B procedure, human-only approval.
  No golden case has an accepted 80-point baseline yet.
- Usage/skill/ROADMAP updated; next steps: face ROI texture A/B, texel-density
  audit, Windows GPU geometry comparison.

## 2026-10-17 — print-check phase 2: orientation metrics + optional CPU wall proxy

- `print-check` now reports overhang area (configurable `overhang_angle_deg`,
  default 45 against `build_direction`, default glTF +Y), bed-contact area
  (`bed_tolerance_mm`, default 0.2), and keeps build-volume fit; areas are
  triangle-area sums converted to mm². Read-only as before.
- Wall thickness is an optional CPU proxy: with `OPENFIGURA_PYMESHLAB_PYTHON`
  pointing at an interpreter with pymeshlab, a worker runs
  `compute_scalar_by_shape_diameter_function_per_vertex` in a subprocess and
  the report carries min/p5/p10/median in mm plus non-finite sample counts;
  the project venv stays stdlib-only and unset runtimes report `unavailable`.
  The first scifi run exposed non-finite SDF samples and invalid JSON (`NaN`);
  the worker now filters finite samples and the report writer refuses NaN.
- Real evidence (`.local/runs/2026-10-16-print-check/`, `*-phase2.out`):
  closed icosphere passes (overhang 14.5% of area, no bed contact, wall p5
  44.04 mm, 0.52 s); bunny has 8 open + 4 non-manifold edges, overhang 10.2%,
  wall p5 28.19 mm, 0.77 s; scifi has 35,462 non-manifold edges, overhang
  6.1%, bed 123.5 mm², wall p5 1.66 mm with 3 of 909,052 samples excluded,
  12.5 s end-to-end.
- Wall proxy is a shape-diameter function, not a calibrated wall measurement;
  self-intersections remain unchecked. **21 printability tests**; full suite
  **624 passed**.

## 2026-10-17 — agent tool-surface survey + bundled OpenFigura skill

- Public-repo survey of Meshy MCP server/CLI/agent-skill and Hi3D MCP setup
  (evidence `.local/runs/2026-10-17-skills-survey/`): tool granularity,
  create/get/wait lifecycle with "never resend a create request" semantics,
  balance/usage, output organization, slicer detection (7), two packaged
  skills with references/ and device-code sign-in. Hi3D uses Streamable HTTP
  + OAuth; Tripo's public docs sitemap has no MCP/agent page (negative
  result only). Findings and our gaps: `docs/2026-10-17-agent-tool-surface-survey.md`.
- Added our own `skills/openfigura/SKILL.md` (AGPL, original content):
  CPU-first positioning, one workflow, safety rules (human visual approval,
  no fake waits, long-run timeouts) and the CLI↔MCP tool map. README and
  usage now state the CPU-first stance; ROADMAP gains a Runtime stance
  section. No third-party code or text copied.

## 2026-10-16 — `print-check`: local printability report with welded topology

- New verb `print-check` / `figura_print_check` (`core/printability.py`,
  engine + CLI + MCP mirrors): reads an embedded GLB with the standard
  library, welds vertices by exact float position (glTF splits vertices for
  normal/UV seams, so raw index topology reports false boundaries), then
  counts open boundary edges, non-manifold edges, exactly-zero-area faces,
  index-duplicate faces, connected shells, and an optional build-volume fit.
  Report-only: wall thickness, overhang, self-intersections and orientation
  are listed as unchecked; nothing is repaired.
- Evidence (`.local/runs/2026-10-16-print-check/`): Blender icosphere
  (320 tri) passes with `fits_build_volume: true`; bunny (30,000 tri) shows
  8 open + 4 non-manifold edges; scifi (958,816 tri) is boundary-closed but
  has 35,462 non-manifold edges and 14 zero-area faces, 1 shell, 4.76 s.
  The first run of this batch exposed the seam-welding bug: the same
  icosphere read 88 false boundary edges and 320 shells before the fix; the
  corrected run is in `closed-ico-welded.out`.
- **14 new tests**; full suite **617 passed**. 5.1.1 in the Meshy/Hi3D
  feature review is marked implemented; ROADMAP proposal marked done.

## 2026-10-16 — Meshy AI and Hi3D (hi3d.ai) public feature and algorithm survey

Evidence root: `.local/runs/2026-10-16-meshy-hi3d-review/`
(per-file sha256 in each `fetch-log.tsv`). Deliverable:
`docs/2026-10-16-meshy-hi3d-feature-review.md`.

- **Meshy**: Next.js/Turbopack app on `cdn.meshy.ai`; public-page observation
  plus a direct CDP endpoint survey (the scenario-attach path was refused by
  the page's service worker), then the public chunk set collected
  (343 JS / 123 MB, CDN throttling retried with curl: 112/112 ok). Static extraction: `/meshyd-api/web` + `agent-api`
  + `/v4/agent/*` (threads/projects/canvas/skills/template-runs/artifacts),
  `/v2/tasks/*` print ops (printability/split-plan/multi-color/part
  segmentation), task-type/art-style/rig-type/animation enums, model ids
  (Meshy-2…7.1, meshy-t2/t2.5, meshy-3d-agent), plan tiers and credit
  tables. Official docs (API pricing, 3D Agent, MCP, CLI) cross-checked;
  docs claims are marked vendor claims in the manual.
- **Hi3D**: Nuxt app, `/_i18n/0_WQbECf/zh/messages.json` (5417/5436 en/zh
  rows → `ui-strings-full.tsv`), chunk closure 719 JS / 17 MB (118 refs
  still unresolved, stated as a limit), public config endpoints fetched
  (`generate/config`, `template/config/list`, desktop version). Found:
  Sparc3D-based Image→3D, 3D Relief (private vs CC BY 4.0), split-to-print
  with mortise/pin/plug/ball connectors + watertight sealing, multi-color,
  embroidery flag, Maker Workshop templates with costs, desktop Agent with
  "Astra" + `$` Skills, MCP consent endpoints.
- **Algorithm findings**: Sparc3D paper (arXiv 2505.14521) documents the
  sparse deformable marching-cubes 1024³ + Sparconv-VAE approach but the
  code is gated by Math Magic (not open). Hi3DGen (local
  `Local/Opensource/Hi3DGen`, MIT, ICCV 2025) is the usable open
  normal-bridging pipeline (BiRefNet → Stable-X normal synthesis → sparse
  structure flow → structured latent flow → mesh; CUDA-only). Meshy
  publishes no algorithm.
- ROADMAP: new Rejected section for the two platforms + four proposed
  borrows (print-check, dry-run plan preview, split/color preview, Hi3DGen
  CUDA trial). No source or test changes in this batch; 603 tests still
  pass.

## 2026-10-16 — prune executed: remove the consumer-less pixel-style contract

- Removed `set-style` / `project-style` end to end per
  `docs/2026-10-16-verb-inventory-and-prune-proposal.md` §2A (the only
  audited public interface with no consumer: `record_style` wrote a ledger
  entry that no renderer or generator read; no pixel renderer exists).
  Deleted `core/style.py` (StyleSpec), `Task.record_style`, both engine
  functions, both CLI parsers, both MCP tools, `tests/test_project_style.py`
  and the style cases in `tests/test_asset_contracts.py`.
- `docs/asset-workflow-foundation.md` now records the removal; historical
  PROGRESS entries stay untouched (append-only rule).
- **603 tests pass** (`python -m pytest tests -q`); `openfigura --help` no
  longer lists the verbs; `mcp_server.build()` still constructs.

## 2026-10-16 — Tripo public feature review continued: full-chunk closure, i18n harvest, prune pass

Evidence root: `.local/runs/2026-10-16-tripo-studio-review/11-full-bundle/`
(README describes method; per-file sha256 in `fetch-log.tsv`).

- Fetched the entry chunk's lazy-load closure from the public CDN
  (`fetch_chunks.py`, 2 transitive rounds, 250 chunks/11 MB;
  bare-urllib UA gets 403, browser UA + studio referer works). Re-ran the
  offline static analysis on the overlaid tree: 281 files, 228 modules
  (`12-full-app-analysis.json`).
- Harvested the runtime zh message bundle
  (`_i18n/390d3dfa/zh/messages.json`, 3964 flattened key→en/zh rows in
  `ui-strings-full.tsv`). Agentic Canvas is now largely `[验]`: node-type
  catalogue, Astra session/turn/run/canvas RPC + SSE event protocol
  (`plan-steps` / `request_user_select` / `astra_card` cards), auto/control
  modes, template system. `/v2/studio/*` paths 51 → 117; msapi RPC methods
  9 → 80.
- Measured vendor limits now on record: Smart UV hard cap tris ≤ 80,000 /
  quads ≤ 40,000; rigging pre-check gates (T-pose hint, polygon limit);
  segmentation Auto/Smart/Complete modes with granularity presets; plan
  concurrency 1/10/100 and batch 30; 8K textures as Max-tier benefit.
- Docs: manual §13 (deep dive + reject list with evidence);
  `docs/2026-10-16-verb-inventory-and-prune-proposal.md` (33 CLI verbs
  audited against tests/PROGRESS/.local evidence; single concrete prune
  candidate: `set-style`/`project-style` has no consumer — proposal only,
  no code touched); `ROADMAP.md` v0.2 statuses refreshed and a formal
  Rejected section added.
- 630 tests still pass; no source or test file changed by this entry.

## 2026-10-16 — MIA-rigged character delivers a four-motion set on Windows GPU

- Reused the MIA neural rig of xiaoman `f322b90d` (52 mixamorig joints, single
  root, passes UniMate preflight directly) and drove UniMate for four prompts,
  explicit gate regions hands-vs-spine/neck/head, 3 reps each, NC licence
  accepted per call. All four delivered a gated clip:
  - walk `win-motion-mia3` sha `20dbdfe7…` (3/3 reps pass)
  - wave `mia-wave` sha `9918a268…` (2/3 pass — gate rejected one rep)
  - jump `mia-jump` sha `2d89dc0e…` (3/3 pass)
  - turn `mia-turn` sha `b21132d7…` (3/3 pass)
  - idle `mia-idle` sha `1e65996a…` (3/3 pass)
- Visual review of frame-30 renders: legs/torso deform cleanly; the residual
  artifacts are (a) loose-pajama underarm stretch on arm-raising motions and
  (b) crude hands inherited from the pixal3d source geometry — neither is a
  rigging fault. Jump's frame-1 camera bounds clip the airborne body (render
  framing, not motion). `visual_approval` remains pending on every clip.
- Batch runner + per-motion logs under `.local/runs/2026-10-10-windows-pull/`
  (run_batch.py, animate-mia-*.log, mia-motion-batch.txt). A first PowerShell
  batch attempt failed entirely on the non-ASCII repo path (`桌面` mangled by
  `powershell -File`) — replaced with a Python runner using absolute paths;
  recorded because it is the same Windows path trap as AGENTS.md notes.
- `.local/catalog.json` created indexing the six delivered motions by sha and
  the three evidence zips (gitignored local ledger, per AGENTS.md).

## 2026-10-16 — borrow batch: preflight symmetry, FBX presets, use-case budgets

From the Tripo public feature review §8.1 (all four items). Evidence root:
`.local/runs/2026-10-16-borrow-batch/`. **630 tests pass** (`python -m
pytest tests -q`).

- **Preflight symmetry**: stdlib PNG-alpha decoder + mirror IoU
  (`core/symmetry.py`); JPEG/no-alpha/>8MP report `unavailable` with a reason,
  never a guess; `asymmetric` adds an advisory warning only. Real mattes:
  dark-knight 2492² measured roughly-symmetric IoU 0.9424 in 1.12 s;
  xiaoman-front 2464² asymmetric 0.8784 in 2.07 s
  (`preflight-dark-knight-matte.out`, `preflight-xiaoman-front-matte.out`).
  Thresholds are declared OpenFigura heuristics, not authority.
- **FBX presets**: `export --format fbx --fbx-preset blender|godot|unity|unreal`
  resolves axes/bake args from `core/export_presets.py`; manifest records the
  resolved arguments + per-preset verification status. Blender round-trip and
  Godot 4.7.2 import verified (`delivery3-*`, `godot-final.json`): godot-preset
  FBX AABB matches the GLB control exactly (delta 0.0); manual-axis negative
  control permutes dims (discriminating). `unity`/`unreal` remain
  convention-only and say so. **Caught a real bug during evidence**: the first
  table authored scale 100 + CUSTOM; measurement showed bake_space_transform
  already converts meter numbers to cm — the fix lands on measured args, and
  the note explains the failure mode.
- **Use-case budgets**: `core/presets.py` (6 use cases with stated bases:
  `vendor-claim` only where Tripo's published ≤50k budget is the anchor),
  `presets`/`figura_presets` verb, `mesh --use-case` filling retopo
  `target_faces` / optimize `ratio` only when unset, resolved values ledgered.
  Real runs: optimize(game) on 30,000-tri bunny → ratio 0.666667 → exactly
  20,000 triangles out (2.14 s); retopo(game) passed target_faces=20000 into
  the pipeline, QuadriFlow still CANCELLED and the watertight remesh
  (70,024 tri, UVs replaced, requires rebake) was kept — same honest limitation
  as the 2026-10-08 entry, now with the budget plumbing verified.
- No changes to generation backends or existing artifacts; sources under
  `src/openfigura/` touched: `core/symmetry.py`, `core/presets.py` (new),
  `core/export_presets.py` (new), `core/preflight.py`, `core/engine.py`,
  `backends/format_export.py`, `backends/format_export_worker.py`, `cli.py`,
  `mcp_server.py`.

## 2026-10-16 — Tripo Studio public feature review: documentation + borrow list

- Ran a local browser-observation build (HEAD `180ba03bf`; npm 6.5.0 lacks
  `capture.limits`) with a dedicated Chrome 155 profile against
  `https://studio.tripo3d.ai/zh`.
  Evidence in `.local/runs/2026-10-16-tripo-studio-review/`: passive inspect,
  recorded page requests/responses (295 requests with bodies, SHA-256
  `79c57ed9…`), exported scripts (142 files, manifest `ec5370f6…`), offline
  static analysis (140 files, 228 modules, `a571cc23…`), home screenshot
  `9e837a50…`.
- Extracted from the bundle (static): 51 `/v2/studio/*` paths, 43-item credits
  table (`Segmentation:40`, `Rigging:20`, `EditMesh:50`…), model versions
  v1.0–v3.1 + `Nexus-v2.0-20260801` (Smart Mesh = P2 preview campaign),
  skeleton types, 9 DCC bridge ports (60600–60690), use-case presets
  (`gaming/animation/3d_printing/…`, default `face_limit` 2e6), gated
  `forge3d` Agentic Canvas chunks (`AccessService/GetAccess` allow-check).
- Unverified and stated as such: anything behind login; terms text still
  unread; headless launch hits Cloudflare 403+Turnstile on a fresh profile.
- Deliverables: `docs/2026-10-16-tripo-studio-feature-review.md` (evidence
  chain, full feature/API/credits maps, borrow list §8); parity doc §10 补记.
  No OpenFigura code changed by this entry.

## 2026-10-14 — MIA neural autorigging runs on Windows CUDA; skinning quality jumps past capsule

- Installed Make-It-Animatable v1 (source commit `8fb51382ff6da556cdb95cc03a48200603f3a493`,
  repo `jasongzy/Make-It-Animatable`) in a dedicated conda env `mia`
  (py3.11.17, conda-forge). Checkpoints fetched from `jasongzy/Make-It-Animatable`
  via hf-mirror, sha256: joints_coarse `389e18f9…`, joints `595587ab…`,
  bw `8ff6abc9…` (1.375 GB). `data/Mixamo/bones.fbx` derived from the author's
  public `data/Standard Run.fbx` by keeping the 52 canonical joints and
  dropping 13 end bones + animation (Blender round-trip, 0 missing) — not a
  placeholder.
- Windows wheel gotchas, all resolved with real logs (`mia-deps*.log`):
  download.pytorch.org resets mid-transfer (WinError 10054 / curl 56) so the
  2.47 GB torch wheel came from the SJTU mirror via a `--http1.1 -C -` resume
  loop; `torch-cluster 1.6.3+pt21cu121` and `pytorch3d 0.7.7+pt2.1.2cu121`
  are prebuilt wheels (no CUDA-extension compile); `timm`/`tensorboard`
  silently pulled torch 2.14.1, breaking the 2.1.2-built wheels, fixed with
  `pip install --force-reinstall --no-deps` of the pinned cu121 torch +
  torchvision. Probe `MIA_READY 2.1.2+cu121 CUDA True` on the RTX 4060.
- `openfigura autorig --backend mia --device cuda` results:
  - scifi-stride: pass, 52 bones, 769,437/769,437 weighted, mapping error 0,
    top-4 mass 96.06%, 50 s.
  - xiaoman (f322b90d): **pass**, 52 bones, 692,442 weighted, error 0, top-4
    mass 99.69%, 42 s. Note: the 2026-10-08 trial recorded MIA *failing* the
    3% continuity gate on the accepted chibi `f0c2798f`; this is a different
    generation and it cleared the gate on CUDA. Not a claim that every chibi
    passes — just that this one did.
- UniMate motion on the MIA rig (mixamorig names pass preflight directly: 52
  joints, 1 root, no duplicates — no re-parent hack needed):
  - walk, explicit regions (hands vs spine/neck/head): **pass, all 3 reps
    cleared the gate** (capsule walk passed only 1 of 3); delivered
    `win-motion-mia3/artifacts/model-motion.glb` sha `20dbdfe7…`.
  - raise-arms: auto-mixamorig gate rejected all 3 (hands reach the head
    region — a real contact), but the driven clip renders a clean arms-overhead
    pose with an **intact torso/back**, versus the capsule raise-arms
    (win-motion9) which tore large stretched triangles across the back.
- Honest residual limits: source hand geometry (pixal3d small fused hands)
  still looks crude after neural skinning — MIA predicts weights, it cannot
  fix bad hand topology; `visual_approval` stays pending on all outputs.

## 2026-10-12 — Windows goes fully green; first delivered UniMate motion

- Developer Mode was enabled on the RTX 4060 box (HKLM AppModelUnlock
  AllowDevelopmentWithoutDevLicense=1, set via an elevated `reg add`). The
  agent's own shell still carries the pre-change token, so the symlink tests
  were re-run under a fresh token via a one-shot scheduled task: the 10
  previously-failing symlink-guard tests all pass, and the whole suite is
  **606 passed, 5 skipped, 0 failed** in 66.27 s
  (`.local/runs/2026-10-10-windows-pull/pytest-full-elevated.txt`). The 10
  reds were confirmed to be a missing `SeCreateSymbolicLinkPrivilege`, not a
  product defect; the guards themselves work on Windows.
- `animate` gained an explicit gate-pair parameter (engine + CLI `--regions`
  file + MCP `regions=`, mirrored). The auto-def-rigify pattern pairs hands
  against spine+pelvis+thigh+shin, which an arms-at-side chibi cannot clear
  even at rest; rather than loosen the auto pattern for everyone and hide an
  acceptance choice inside the framework, a caller can now pin
  `regions={'a':[...],'b':[...]}` and it is recorded verbatim as
  `gate_regions` in the ledger. Default `None` keeps auto-derivation.
- First delivered motion on this box: task `win-motion7`, prompt "An object
  walks forward.", 3 reps, NC licence accepted, `--regions` = hands vs the
  spine chain (the repo's own `xiaoman-contact-v2` convention). Gate verdicts
  per clip: rep_0 **fail** (406 crossing triangles, first violation frame 1),
  rep_1 **pass**, rep_2 **pass**; rep_1 delivered as `model-motion.glb`,
  sha256 `92a342107d3e9230139f270172347f279c012e98bca751d612e8087d123e010f`,
  35 joints, one animation clip, skinning intact. The gate discriminated
  between repetitions — not a rubber stamp. Renders reviewed: frame-30 side
  view shows a genuine stride (lead foot heel-off, trailing knee bent).
  `visual_approval` stays pending (human-only field).
- Second gate-passing delivery: task `win-motion9`, prompt "An object raises
  both arms high.", `--regions` = hands vs the three core spine bones (the
  exact `xiaoman-contact-v2` set). Gate: rep_0 fail, rep_1 **pass** (sha256
  `1d1c0249c0def7de4dec5081d08630b64549a8305ce272fb49478d0584931230`), rep_2
  fail — again only one of three repetitions cleared the gate.
- Two findings this surfaced, both honest:
  1. The `auto-def-rigify` pattern (hands vs spine+pelvis+thigh+shin) is
     **unsatisfiable for a capsule-skinned arms-at-side chibi**: the rest
     pose already has hand vertices bleeding into the thigh region, so every
     clip fails at `first_violation: frame 1` before any motion — confirmed
     on `win-motion8` (raise-arms, auto regions, all three reps fail at
     frame 1). This is why an explicit human-pinned pair is needed, not a
     bug in the evaluator.
  2. Passing the contact gate is **not** visual acceptance. The delivered
     raise-arms clip clears the geometry gate but its frame-30 render shows
     severe capsule deformation (large stretched triangles dragged across
     the back by the raised arm). The walk (win-motion7) deforms cleanly.
     `visual_approval` remains pending and a human reviewing these would
     very likely reject win-motion9 on deformation despite its gate pass —
     which is exactly the two-gate separation the project intends.
- Suite count reconciliation for the record: this checkout collects 611 tests
  here (603 baseline + 8 new regions tests). PROGRESS's "615 passed" was
  logged on the macOS box at commit 95d4b89; 83d0da5 added no files under
  `tests/`, so the 12-test gap is not in git — presumed uncommitted macOS-
  side local files. Needs an inventory from that machine; not resolvable here.

## 2026-10-11 — first full Windows UniMate chain: sample pass, drive pass, gate honestly fails

- Environment built from `docs/windows-gpu-run-guide.md` on the RTX 4060 box:
  Miniconda (env `unimate`, py3.10, created `--override-channels -c
  conda-forge` because the default-channel ToS gate silently killed the
  first `conda create`); UniMate pinned commit fetched via gh-proxy mirror
  and verified `git rev-parse HEAD` = b78c7807df7cf4231d4e67f8d0ece29c5e11025b;
  weights from hf-mirror (checkpoint_step_150000.pt sha256
  f991ddd87262c251f4681d18297a6163ab4f139daa28c86d5ef0a66771df7bc6, LICENSE
  kept beside them); `HF_ENDPOINT=https://hf-mirror.com` persisted (T5
  tokenizer download otherwise ConnectTimeouts — sampler-probe1/2.log).
  Portable Blender 4.0.2 at C:\openfigura (upstream pins bpy 4.0; Blender
  5.2 removed Action.fcurves — drive job stderr preserved).
- Character: no rigged GLB existed on this box, so the rigify path ran
  end-to-end first. Measured calibration v1 (Z-slice landmarks, tools in
  `.local/runs/2026-10-10-windows-pull/tools/`): capsule bind 692,442/
  692,442 vertices weighted, 35 deform joints, 18.01 s; OutwardGesture
  frame-15 renders reviewed (limbs bend at the right places; chibi hands
  remain pointy — no finger chains, as documented). `visual_approval`
  stays pending.
- UniMate adapter preflight refused the rigify export (11 joint-roots; it
  requires exactly one). Fixed with a transform-compensated re-parent under
  DEF-spine (world matrices verified bit-identical, worst diff 0.000e+00).
  My one-off GLB writers initially left the header total_length stale —
  upstream's strict reader refused it ("Bad GLB: file size doesn't match",
  animate-run1 ledger); the engine's own lenient inspect had passed it.
  Tools fixed and archived; repo code untouched by this issue.
- First-run adapter/upstream findings, each fixed with the failure kept in
  the ledger: (1) `base.run` decoded child UTF-8 through cp1252 and crashed
  the reader thread — now explicit UTF-8/replace; (2) rig_preprocess is
  subcommand-based ({run,verify}) — adapter now passes `run`; (3) drive
  needs `OPENFIGURA_UNIMATE_BLENDER` (see above) — adapter override added;
  (4) numpy-2 pickles in cond.npy/motions are unreadable by Blender 4.0's
  numpy 1.x — shipped `unimate_numpy_compat.py` as a --python pre-script
  instead of touching Blender's ABI or upstream's checkout; (5) Blender's
  bundled python additionally needs loguru/tqdm/Motion/matplotlib/imageio
  and a CPU torch (Motion's dep resolver pulled 2.14.1 whose DLL init fails
  — pinned 2.5.1+cpu); (6) the contact gate's auto regions only matched
  mixamorig names — extended with `auto-def-rigify` (DEF-hand vs
  DEF-spine/pelvis/thigh/shin, same semantics).
- Full chain, task win-motion6 (prompt "An object walks forward.", 3 reps,
  NC license accepted and recorded, reviewed annotation reused):
  rig_preprocess **pass** 58.4 s → sample **pass** on GPU → manifest
  **pass** → drive **pass** ×3 (GLB+FBX each) → gate **fail ×3**: real
  geometry, hands/sleeves intersect the thigh-pelvis region from frame 1
  (250 rows, max 2851 crossing triangles, min distance ~0) → all three
  clips quarantined to `artifacts/rejected/8bd32a2127f54c29affb9963953e1992/`.
  No delivery. This is the ledger working as designed, not a crash.
- Open decisions for the primary checkout (not unilaterally "fixed" here):
  gate region semantics for arms-at-side characters (auto regions include
  legs; the repo's own calibration contact_checks convention uses hand vs
  torso only — animate currently ignores calibration regions); the
  615-vs-603 suite-count reconciliation; Windows Developer Mode for the
  10 symlink-guard tests; repo-wide EOL policy (LICENSE/.gitignore/NOTICE
  blobs are stored CRLF upstream).
- Evidence: `.local/runs/2026-10-10-windows-pull/` (animate-run1..7 logs,
  sampler-probe1/2, drive-probe1/2, gate repair report, pytest-chain.txt
  10F/588P/5S, freeze-*.txt ×3, nvidia-smi.txt, tools/). Task directories:
  `C:\openfigura\work\win-tasks\` (win-xiaoman-pose, win-motion2..6).

## 2026-10-10 — Windows port fixes: POSIX paths, thread-safe ledger lock, cross-platform fake runtime (19→10)

- Correction to the entry below (its item 2 characterization was imprecise):
  the executor tests pass clean POSIX literals as INPUT refs; backslashes
  entered only in production code — engine.py declared stage outputs via
  `str(path.relative_to(root))`, then the AssetRef contract (contracts.py,
  `'\\' in path` rule) correctly refused them on Windows. Fixed by
  normalizing all 23 `str(...relative_to...)` sites in core/engine.py to
  `.as_posix()` (identical bytes on POSIX, so macOS/Python behavior is
  unchanged; established repo convention already used at engine.py:351+).
  This also fixes the refine_texture `model.svviews\transforms.json`
  ledger-key case and the latent render-stage variant.
- core/task.py `_ledger_lock`: msvcrt byte-range locks are per-process, so
  same-process threads raised OSError errno 36 instead of queueing (the
  docstring promised threads). Added a keyed in-process threading.Lock in
  front of the fd lock on both platforms (never nested; Task.record is the
  only caller). POSIX flock semantics unchanged.
- tests/test_pixal3d.py: the fake trellis-cli runtime was a shebang sh
  script, non-executable on Windows (WinError 193). New `_fake_runtime`
  helper writes the sh script on POSIX and a `.cmd` on Windows whose
  `"%~dpn2_cutout.png"` matches the sh fake's `${2%.glb}_cutout.png` argv
  contract (cutout lands next to the output glb, absolute argv2).
- Result: `.venv\Scripts\python.exe -m pytest tests -q` → **10 failed,
  588 passed, 5 skipped**, 28 s class of run; log
  `.local/runs/2026-10-10-windows-pull/pytest-after-portfix.txt`. The
  remaining 10 are all the symlink-guard tests failing at `os.symlink`
  with WinError 1314 (fixture cannot build its scenario without symlink
  privilege: enable Windows Developer Mode or run elevated — once enabled,
  these guards execute for real on this box).

## 2026-10-10 — first Windows baseline on 83d0da5 (RTX 4060 box)

- Adopted remote wholesale: `git fetch origin` showed main force-rewritten
  (email rewrite); `git cherry` proved all 15 pre-rewrite local commits are
  patch-equivalent inside origin/main, so `git reset --hard origin/main`
  loses nothing. HEAD `83d0da5`, verified `git log -1 --format=%H` =
  83d0da5c6000f152e8b4617504ebc4deb6f68597.
- Pre-existing conflicted state was an unresolved `git stash apply` of
  "desktop-clone WIP before email rewrite" (markers `Updated upstream /
  Stashed changes`, no MERGE_HEAD). The stash was kept (stash@{0}) and the
  applied copies were additionally snapshotted to
  `%TEMP%\opencode\pre-pull-wip-20261010\` before the reset.
  `tests/test_golden_runner.py` was an untracked local leftover asserting a
  `--jobs` flag that run_golden.py never had in git; removed, backup kept.
- EOL trap, honestly recorded: the `reset --hard` ran while
  `core.autocrlf=true` (global), leaving CRLF working files that git still
  called clean via the stat cache; touching PROGRESS.md then committed a
  whole-file CRLF blob (1091-line diff). Recovered byte-exactly with
  `git restore --source=83d0da5 --staged --worktree docs/PROGRESS.md` and
  re-added the entry; `git checkout-index -f -a` normalized the rest of the
  worktree to LF. This is the recurrence `.gitattributes` above now pins
  against for vendored sources.
- Test baseline: `.venv\Scripts\python.exe -m pytest tests -q` (Python
  3.14.2, `pip install -e ".[dev,detail]"`) → **19 failed, 579 passed,
  5 skipped, 603 collected**, 28.08 s, exit 1. Logs:
  `.local/runs/2026-10-10-windows-pull/pytest.txt` (pre-fix, 21 failed) and
  `pytest-final.txt` (post-fix). Failures are five distinct causes:
  1. **10× symlink-guard tests** die before asserting: `os.symlink` raises
     WinError 1314 (no privilege; Developer Mode/admin not enabled).
     Environment gap — the guards themselves are untested on Windows.
  2. **6× "asset path must be a safe POSIX relative path"** from
     engine.py:1785 (stages bake/export/skin-check×2/skin-probe/animate):
     executor tests pass absolute Windows paths where the engine contract
     wants POSIX relative. Real porting gap.
  3. **1× WinError 193** in test_pixal3d: the fake backend fixture is a
     shebang shell script, non-executable on Windows. Test-fixture gap.
  4. **1× OSError Errno 36** in test_project_style concurrent clients:
     core/task.py:49 `msvcrt.locking` byte-range locks are per-process, so
     same-process contention raises instead of serializing like
     `fcntl.flock`. Real product gap on Windows.
  5. **1× KeyError 'model.svviews/transforms.json'** in test_refine_texture:
     asset keys written with backslash separators on Windows. Real porting
     gap.
- Fixed on this box: test_faceverse_vendor hash mismatch root-caused to
  global `core.autocrlf=true` + no `.gitattributes` (vendor files checked
  out CRLF, hashes recorded against LF). Set repo-local
  `git config core.autocrlf false`, re-checked-out `_vendor/faceverse_v4`
  → those 3 tests pass. Repo should carry a `.gitattributes` pinning
  `-text` for vendored sources so this cannot recur.
- Ledger reconciliation open item: PROGRESS records **615 passed** at
  95d4b89 and 83d0da5 adds no tests under `tests/`, yet this tree collects
  603 here. 12 tests are not in git — presumed uncommitted Mac-side local
  files; needs an inventory from that machine.
- `openfigura backends` on this box, exit 0, honest: available = blender
  5.2 + all blender-* gates + gltf-pivot + photo-paint + rigify + **pixal3d
  CUDA runtime** (`C:\openfigura\runtime\pixal3d-0.10.1\trellis-cli.exe`);
  unavailable with reasons = unimate (three OPENFIGURA_UNIMATE_* env vars
  unset, see `docs/windows-gpu-run-guide.md`), mediapipe-face, mia,
  native-motion.
## 2026-10-08 — asset/style contracts and durable workflow foundation

- Source review: `docs/2026-10-08-ecosystem-deep-review.md`; added source-only
  checkouts for GodotPixelRenderer, Pixelorama and pixel-art-addon-mod under
  Desktop Local/Opensource. No new model/runtime installed or Studio code copied.
- Immutable AssetRef and StyleSpec v1: strict paths/hashes, relocation-safe asset
  verification, palette/size/FPS/anchor validation. Shared engine `set-style` and
  `project-style` have matching CLI/MCP entrypoints; parameters alone do not render.
- SQLite stage store: atomic claim, pass/fail history, new resume attempts,
  same-task cache with input/output revalidation. CLI/MCP `workflow-submit/status/
  cancel/resume` record/query stages; no backend dispatch, DAG or GPU leases yet.
- Review repros fixed: cache hardlink/rejected symlink acceptance, stale-client
  style revision loss, and export file mutation. Task.record serializes writers
  and atomically publishes ledger JSON; GLB export validates a private snapshot
  and publishes verified copied bytes. Windows locking branch is not runtime-tested.
- Tests: `PYTHONPATH=src /Users/reynoldhu/Desktop/OpenFigura/.venv/bin/python -m
  pytest tests -q`: **157 passed**. Isolated Python 3.14 environment with pytest
  only: **151 passed, 5 skipped** (optional image/MCP integrations).
- Real imported Xiaoman GLB proof: Desktop `openfigura-foundation-proof-2026-10-08/`
  contains `probe.py`, `summary.json`, `style.json`, task databases and a delivery.
  Two clients yielded one running claim/one refusal; cache reuse and backend-version
  invalidation worked, cancel/resume preserved attempts, MCP snapshot matched core,
  exported SHA-256 matched the unchanged original. No generation, rig fitting,
  motion or pixel art improvement was performed in this proof.
- Wheel: `python -m pip wheel . --no-deps` produced
  `package-2e3eb21/openfigura-0.1.0-py3-none-any.whl` in the evidence folder;
  verified contracts/style/workflow modules and existing Godot worker, with no
  GLB/Blend/weights/task databases bundled.
- Developer guide: `docs/asset-workflow-foundation.md`. Automatic execution,
  GPU scheduling, pixel output, topology/baking, HTTP and IDE remain planned.

## 2026-10-08 — external neural rigging/motion tools, 3DGenStudio review

- Implemented `autorig`/`figura_autorig` using external MIA v1 CPU prediction;
  no hand-supplied joint coordinates. Installed isolated runtime, verified three
  checkpoint hashes, and derived a compatible public-example template without
  bypassing gated dataset access. Model code/assets not vendored.
- Modern trimesh sampling ignored the configured seed; failed repro assertion
  preserved, explicit Generator fix added. Xiaoman A/B skeleton and fit outputs
  are now identical but **rejected** for wrist continuity/placement. No new
  accepted Xiaoman neural asset. Bunny control passes; core/MCP GLB, skeleton and
  weight bytes match. Source original hashes unchanged.
- Added `retarget`/`figura_retarget`: native Godot pose transfer, Blender IK and
  BVH steering, compulsory regional contact/export checks. Actual raw motion
  failed hand/head contact; corrected control passed31 frames×2 hand/body pairs,
  reimported final GLB also passed. Export-only-corrected-clip regression fixed.
  Experimental; no full collision/cloth/ground-contact or walk-quality claim.
- **73 tests passed**. Real evidence:
  `~/Desktop/openfigura-neural-rig-trial-2026-10-07/`; report
  `docs/2026-10-08-neural-rig-trial.md`, runtime manifest and user-facing tool guide.
- Cloned/read 3DGenStudio at `3095871a…`. Restricted Community License means no
  project code copied. Reviewed Comfy workflows, topology/UV/bake/skin transfer,
  SkinTokens, motion services and backend batches. Independently cloned original
  SkinTokens/MocapAnything; no GPU service installed or claimed working. Findings
  and prioritized independent integration plan:
  `docs/2026-10-08-3dgenstudio-review.md`.

## 2026-10-07 — correction: rejected hand penetration, regional export gate

- User rejected the original motion for hand/garment penetration. The earlier
  playback proof is not accepted animation quality. Reproduction found crossings
  at frames 8–23, peak 2520 triangle pairs, frame15 1448.
- Added calibrated regional BVH intersection and vertex-clearance checks at every
  integer frame; animated rig exports require regions. Failed/empty checks block
  export, no silent unchecked adapter result. Old fixture now reproduces failure.
- Corrected only upper-arm midpoint Z rotation (−0.5→+0.5 radians). Both native rig
  and reimported GLB passed 30 frames × 2 configured hand/body pairs; minimum vertex
  distances 0.02694814 and 0.02701126 world units. Not a cloth solver or global
  collision guarantee; transition triangles and continuous-time checks excluded.
- Source unchanged. Actual 15 sampled Cycles frames, side view, before/after GIF:
  `~/Desktop/openfigura-contact-fix-2026-10-07/`. Report/reproducible commands in
  `docs/2026-10-07-contact-correction.md`. **55 tests passed**. New fixture
  `examples/calibration/xiaoman-contact-v2.json`; visual approval still pending.

## 2026-10-07 — experimental calibrated Rigify + real motion proof

- Added shared `rig` / `figura_rig` with explicit basic-human bone calibration,
  independent GLB/Blend candidates, source/calibration hashes and no silent skinning
  fallback. Optional calibrated FK keys export clips. No finger repair, finger
  chains, neural joint fitting or production-skinning claim.
- Original accepted chibi SHA remained unchanged. Core capsule candidate kept
  **972,414 triangles**, assigned **725,981 vertices**, exported **35 deform joints**
  and a **30-frame CalibrationWave** clip. Native operation **7.06s**, output SHA
  `11c9c64df5cf0deb57dd47030efed611049bd6961526712f669956d47f4a5499`.
  Evidence: `~/Desktop/openfigura-rig-trial-2026-10-07/core-rig/`.
- Automatic Bone Heat failed on raw and welded/decimated prototypes; the actual
  default core method also failed with **0/725,981 weighted vertices**, exit 1,
  and no GLB/fallback. `automatic-skin-check/provenance.json` and artifact log tails.
  Decimation damaged static appearance, so no simplification was integrated.
- Reimported exported GLB and measured max vertex displacement **0.20876** world
  units at frame15 (height **0.88679**). Fifteen actual Cycles pose frames and a
  side check, MP4/GIF. Separate Godot preview played the exported clip and recorded
  **31 actual frames**, 480x640/24fps, Apple M5 compatibility renderer. No changes
  to the Tarotist 2D game. Report: `docs/2026-10-07-rig-motion-proof.md`.
- Renderer now supports selected pose frames with frame-1 camera bounds and
  excludes hidden importer bone widgets (including invisible-collection Icosphere).
  Added Python-exit-code handling. Inspection reports skin/joint/clip metadata.
- **45 tests passed**, including fake rig failure/source-preservation checks,
  calibration mismatch, pose forwarding and hidden-widget regressions. MCP stdio
  discovery exposes `figura_rig`; wheel includes worker and third-party notices.
  Native CLI pose rendering verified. `docs/calibrated-rigging.md` documents limits;
  `examples/calibration/xiaoman-basic-v1.json` is source-hash-pinned, not generic.
- Candidate remains **experimental / visual approval pending**. Capsule weights
  can cause contact/cloth/joint issues; gesture proof is not a validated walk cycle.

## 2026-10-07 — source checkouts and calibrated texture refinement integrated

- First batch committed/pushed as `32a71d6` (auto-matte + detail research),
  22 tests passed before push. GitHub reported owner bypass of protected-main
  PR/scanning rules; no rules changed.
- All five requested upstreams cloned under `~/Desktop/Local/Opensource/`.
  Exact revisions/license-file hashes in `docs/upstream-source-manifest.json`;
  selected code findings and rigging options in
  `docs/2026-10-07-upstream-integration-rigging.md`. Neural setup scripts/weights
  not installed. The project venv received only the `detail` extra (numpy/Pillow).
- Integrated attributed Apache-2.0 image-to-3dlab projection, unchanged vendor
  source plus OpenFigura validation/ROI/strength wrapper. Engine verb mirrored
  by `refine-texture` and `figura_refine_texture`; separate candidate preserves
  original geometry. Render/inspect/export select candidates via `artifact`.
  Documentation: `docs/texture-refinement.md`.
- Generation records hashes of native raw PLY, BaseColor and SV camera/images
  when present, preserving evidence for pre/postprocess detail investigations.
- Real scifi core flow: refinement **8.54s**, candidate SHA
  `ca2d5ee7b63f051a15db32f93e7ecd353ea1df79a3c1ccc4c3a39d89a1a900fc`,
  identical to prior isolated ROI-texture trial; inspection, four Blender renders
  (**24.61s**) and export succeeded. Installed CLI also reproduced that hash.
  Evidence: `~/Desktop/openfigura-integration-2026-10-07/`.
- Verification: **33 tests passed** with optional numeric projection/occlusion
  tests; bare core previously **31 passed / 2 skipped**. MCP stdio initialize +
  tools/list exposes refinement and candidate artifact schema. Wheel build passed
  and includes third-party LICENSE/NOTICE. Updated setuptools floor and removed
  obsolete license classifier to resolve the actual packaging failure.
- No finger geometry repair, neural geometry backend, rigging/skinning/animation
  implementation or new visual approval claimed. The rejected raw-wire candidate
  was not integrated as a production feature.

## 2026-10-07 — scifi-stride detail investigation; local improvement, no accepted asset

- User rejected the eight-case Mac run as unusable. Its `11/11` result is
  pipeline/structure success, not visual acceptance; no baseline promoted.
- Research and isolated trials: `~/Desktop/openfigura-scifi-detail-2026-10-07/`;
  report: `docs/2026-10-07-scifi-detail-research.md`. Production source untouched.
- Pinned runtime source confirms long-edge-1024 preprocessing, 512/1024
  conditioning, and a 1024 floor that can exceed the requested token budget.
  Cropped-head trial produced **16,250 HR tokens despite max_tokens=8192**;
  stopped after **1116.99s** to prioritize observed postprocess detail loss.
  `roi-generation/provenance.json` records `cancelled`, exit -15. No ROI mesh
  was produced; no crop-quality claim.
- Executed Apache-2.0 `image-to-3dlab` photo projection (commit
  `10e007b1998c5ffed0b09e16d4218c05a1803afb`), retaining LICENSE/NOTICE.
  Whole-view projection introduced seams and painted missing wire onto cloth;
  manually gated helmet/torso ROIs are the conservative candidate. **4.70s**
  projection, **958,816 triangles**. Non-BaseColor buffer views and unpainted
  texels verified identical. `roi-texture/provenance.json`, `verification.json`.
- Raw PLY has **4,337,116 triangles**; final GLB has **958,816**. Same-camera
  clay renders show loss of portions of the thin wire across postprocessing;
  which individual remesh/simplify/component-clean stage causes it is not
  isolated. PLY/GLB axis conversion checked against `mesh_glb.cpp`.
- Retaining **52,266** source-supported raw thin faces yields **1,011,082**
  triangles, with existing body buffers preserved. Four-view renders expose
  broken/floating fragments: raw prediction is also defective. Diagnostic
  only, not a usable repaired asset. `detail-retained/provenance.json`.
- Each candidate has six real Blender renders (four views plus head/torso),
  structural inspection and verified GLB hashes. Local texture detail improves
  by reviewer observation; geometry/material fidelity still fails the intended
  finished-asset standard. Human visual approval remains pending.

## 2026-10-07 — macOS golden suite 11/11; auto-matte preprocessing added

- **First complete local run of the shipped suite** (`scripts/run_golden.py
  --emit-candidates`, 2026-10-06 21:39 → 10-07 01:36): `GOLDEN: 11 cases,
  0 failed` — 3 gate fixtures + 8 real generations, each `inspect ok:true`,
  947k–989k triangles, 4 neutral renders (all `pass/4`). Host: Apple M5/16GB,
  Metal `trellis-cli` v0.10.1-desktop-alpha, weights `raven38/pixal3d-sv-q8_0-v1`
  + `birefnet.gguf`. Generation 187.9 min total (696–2562 s/case, avg 23.5 min),
  matte 134–238 s/case. Evidence (run log, per-case provenance/inspect/renders/
  GLBs/cutouts): `~/Desktop/openfigura-golden-run-2026-10-06/`.
  No baselines promoted; `visual_approval` untouched (human-only field).
- **Raw inputs were hard-blocked before the fix**: the SV flow refuses
  non-alpha input (`input image has no real alpha matte`); the blocked first
  attempt (3 gates pass, crouch-pose exit 1) is preserved in the same evidence
  dir as `blocked-raw-input-attempt.log`.
- **New: backend-declared preprocess stage.** `core/engine.generate` runs an
  optional `backend.prepare_input` before generation and records a separate
  `preprocess` ledger entry (command, exit, wall, input/output sha256).
  `pixal3d.prepare_input` auto-mattes no-alpha inputs via the runtime's own
  `--bg-only` (BiRefNet when `birefnet.gguf` is present, threshold fallback)
  and generates from `artifacts/matte_cutout.png`; `matte: "off"` skips it.
  Device/OS differences stay inside the runtime; the adapter only reports
  `capabilities().notes.platform`. Docs: usage.md §2–3, design.md backend
  protocol. `.venv/bin/python -m pytest tests -q`: **22/22**.
- Not verified/claimed: visual fidelity (human review pending), a Windows
  rerun of the new stage, device selection (`gpu`/`tex_res` forwarding remains
  the prior audit gap), baseline promotion, cross-run hash reproducibility.

## 2026-10-06 — Windows result pack quality / mesh / GPU audit

- Review only; production source unchanged. `docs/2026-10-06-quality-mesh-gpu-audit.md`
  distinguishes this local `86ec07a` tree from unprovided Windows changes.
- All 11 supplied GLBs match manifest hashes/sizes; all 8 local golden inputs match
  Windows provenance hashes. The afternoon accepted reference is a different image.
- Same-scene Blender re-renders (material, clay, base-color emission) and measured
  mesh/UV reports: `/Users/reynoldhu/Desktop/Local/Opensource/openfigura-quality-audit-2026-10-06/`.
  Windows eye defects persist across render modes; no quality fix claimed.
- Pure diagnostic reproductions: `gpu`/`tex_res` parameters silently omitted by
  local command builder; duplicate Task.create(name) clears previous entries.
  Current Cycles renderer does not explicitly configure GPU compute.
- Local `.venv/bin/python -m pytest tests -q`: 17/17 pass. Windows pack's 22-test
  claim and jobs/quality implementation remain unverified without that source.

## 2026-10-05 — golden suite populated + environment gate + testing guide

- **8 real inputs committed** under `golden/cases/` (user-generated via
  GPT Image, sha256 pinned in each `case.json`): 5 planned difficulty
  axes + 3 user-supplied stretch cases (`scifi-stride`, `crouch-pose`,
  `head-sculpt`) that deliberately violate A-pose/full-body guidance to
  measure pipeline stretch.
- **3 gate fixtures derived mechanically** by `golden/make_broken.py`
  (stdlib + sips only): tiny 170px→ERROR, 4×strip aspect 3.09→ERROR,
  25% JPEG→WARNING. All three pass `run_golden --case broken-*`
  **because the gate bites** — verified output recorded in the run.
- **`syscheck` verb added** (CLI + `figura_syscheck`): OS/arch/RAM/disk/
  GPU best-effort probe + backend availability → ready/capable/blocked
  verdict with verbatim problems. Verified on this host: 17.2 GB RAM
  detected via `sysctl hw.memsize`, Apple M5 GPU listed, blocked without
  runtime env vars (correct). Floors documented in testing guide.
- **`docs/testing-guide.md`**: run shipped suite, evaluation criteria
  (gate correctness → structural → speed-with-hardware-class → fidelity
  → reproducibility), build-your-own-cases walkthrough, honest reporting
  rules. Speed must always be reported as a
  `wall · host · backend · res` tuple; the 3–8× 4070 estimate is marked
  unverified on purpose.
- Preflight roster run on all 11 inputs: 8 good pass with the expected
  single "no alpha" warning (raw AIGC outputs on white), 3 broken behave
  as declared. 17/17 tests green.

## 2026-10-05 — bilingual user guidance vs. maintainer fixtures split

- `docs/input-guide.md`: user-facing, prompt templates 0/A–D in Chinese +
  English (master template with one bracket to fill; model-family advice
  for 豆包/即梦/通义/可灵 vs GPT Image/Midjourney/Grok), bilingual
  finishing steps and failure gallery.
- `golden/prompts.md`: the 5 difficulty-spread test fixtures + 3
  deliberately broken variants with expected preflight verdicts —
  explicitly labeled maintainer suite, separate from user guidance.
- Logo landed (`assets/`, user-designed), README header + `llms.txt`
  agent index added.

## 2026-10-05 — input contract + golden-case harness

- **Preflight landed as a gate, not prose**: `core/preflight.py` runs
  stdlib PNG/JPEG header checks; `engine.generate` refuses on errors and
  records every check in the ledger; CLI (`openfigura preflight`) and MCP
  (`figura_preflight`) expose it. Rules in `docs/input-quality.md`
  (≥512px hard floor, ≥1024px recommended, sheet-aspect warning, PNG-over-
  JPEG, matte-damage lessons from the 2026-10-05 trial).
- **Golden-case format + runner** (`golden/README.md`,
  `scripts/run_golden.py`): input+case.json committed, baselines promoted
  only by humans, `--emit-candidates` for review, strict-hash optional
  because same-seed reproducibility is machine-dependent. First real case
  awaits user-supplied images.
- 15/15 tests green (7 new preflight tests on synthetic stdlib-built
  images; engine tests updated to stage valid PNGs, which is exactly the
  gate doing its job — the old fake `b"\x89PNG fake"` input now refuses
  to generate).

## 2026-10-05 — v0.1 tool layer lands

- **MCP server verified over real stdio**: spawned `openfigura-mcp`,
  `initialize` → `tools/list` (6 tools) → `tools/call figura_backends`
  returned live probe results (blender: available). mcp 2.3.0; dual import
  shim for mcp 1.x (`MCPServer`/`FastMCP`).
- **CLI verified end-to-end on a real asset**: task workspace → structural
  inspection of the 972,414-triangle Pixal3D GLB (PBR refs, UV, normals
  all pass) → 4 auto-framed Cycles renders → export with manifest; GLB
  sha256 `f0c2798f…48bd57` matches the tarotist-xiaoman source artifact.
- **Blender render backend fixes found by smoke, not by reading**:
  Blender 5.2 subprocess drops custom env vars (config passed via file +
  argv after `--`); `Vector.rotate` needs a Matrix; glTF importer models
  face +Y (`--facing 180` corrects Pixal3D output). All three were silent
  or ugly failures before the real run.
- **8/8 tests green** (`python -m pytest tests -q`): fake-backend
  generate→inspect→export, export refusal on broken GLB, pixal3d
  discovery/capability/command-shape (command pinned to the invocation
  proven in tarotist-xiaoman `loop/logs/2026-10-05-pixal-local-trial.md`).
- Licensing landed: AGPL-3.0 + output exemption (`LICENSES.md`),
  `TRADEMARK.md`, `NOTICE`, DCO-based `CONTRIBUTING.md`.

## 2026-10-05 — upstream facts this design stands on

- **Pixal3D local generation is real**: Apple M5 / 16GB, Metal runtime
  `v0.10.1-desktop-alpha`, weights `raven38/pixal3d-sv-q8_0-v1` (9/9 sha256
  verified), seed 42, res 1024 → textured GLB in 27m15s. Evidence, command
  line, memory figures and known defects (eye highlights, occluded ears,
  foot flakes): `tarotist-xiaoman/art/experiments/2026-10-05-pixal-local/`
  and its loop log. User aesthetic verdict on the result: approved
  ("效果非常好"), which is what motivated this project.
- **What the LLM did in that run**: assembled one CLI command. The quality
  came from the dedicated 3D model, not from the agent — the founding
  premise of this tool layer.
- **Hand-written Blender geometry (v4 route) is the ceiling of the
  LLM-models-directly approach**: complete and controllable, but visibly
  below generator fidelity on face/hair — do not rebuild that as a product.

## Known gaps / honest limits

- `figura_generate` has not yet run a *real* generation through
  OpenFigura itself (only the borrowed artifact; the command builder is
  unit-tested against the proven invocation). First real run is v0.2 item 0.
- Facing/up-axis conventions exist only for pixal3d; other backends TBD.
- No retopo/rig/skin/animate verbs yet — the entire "make it move" line is
  v0.2 and unproven in-repo.
- No CI yet; tests run locally under `.venv` (Python 3.14).
- Visual approval is never recorded as pass by agents; `visual_approval`
  in ledgers stays `pending` until the user says otherwise.

### 2026-10-08 — Independent review: failed candidate isolation

The independent review reproduced a rejected retarget GLB still being exportable
from its normal artifact name. `autorig` and `retarget` now move failed tool-owned
GLB/Blend candidates into unique `artifacts/rejected/<id>/` folders and record
those paths in the failure ledger. Originals and diagnostic files are preserved;
the export API accepts only top-level artifact filenames. Two regression tests
failed before this change and pass afterward. Fresh full suite: **75 passed**.
The Godot worker also explicitly rejects references containing only RESET clips.

After the final worker change, the actual Godot→Blender motion pipeline was rerun
successfully in `~/Desktop/openfigura-neural-rig-trial-2026-10-07/tasks/bunny-motion-review-final/`.
The final wheel was rebuilt and checked for the Godot worker and MIA attribution
resources; build log is `package-build-final.log` in that evidence root.

### 2026-10-08 (evening) — Real executor, mesh tools and motion playback evidence

Work continues on branch `codex/3d-loop` (worktree
`~/.codex/worktrees/openfigura-3d-loop`); loop state lives in `loop/`.

- **`engine.execute` landed** (L02): runs the real verbs (inspect/generate/
  render/rig/autorig/retarget/export/mesh) inside a durable stage with a
  private sandbox `stages/<stage_id>/`, hash-verified inputs, declared
  outputs, pass/fail recorded in both the stage DB and the provenance
  ledger; identical verified requests reuse the cached pass. Codex wrote
  7 failing TDD tests on 2026-10-08; all now pass. Suite: **180 passed**
  (`python -m pytest tests -q`, Python 3.14 venv).
- **Mesh tools registered and mirrored** (L03): `blender-mesh-tools` in the
  registry, `mesh` verb in engine, `openfigura mesh|execute` in CLI,
  `figura_mesh|figura_execute` in MCP.
- **Real Blender run** on the 958,816-triangle scifi-stride model
  (evidence `~/Desktop/openfigura-3d-loop-2026-10-08/logs/`):
  `mesh optimize ratio=0.1` → 95,881 tris in 6.75 s, output+report hashed;
  `mesh collision` pass in 0.87 s; chained `inspect` of the optimized GLB
  pass; `mesh segment` **failed honestly**: the generator mesh has 8,090
  connected components (noise islands), the `max_parts` guard aborted
  before writing anything, and the stage records the exact reason. Part
  decomposition therefore needs semantic segmentation, not connectivity —
  recorded as an L04 finding, not papered over.
- **Motion chain via the executor**: retarget of the MIA autorigged bunny
  against the stored Mixamo clip passed in 5.47 s (regional contact
  validation enforced by the verb, 31 frames; outputs
  `model-animated.glb` + `model-animated.blend` as verified stage refs).
  Probing the produced .blend headless (Blender 5.2.2): action
  `NativeRetargetIKContactTrial` spans frames 1–31, 520 channels; 11
  sampled leg/arm/spine pose bones all change translation at frames
  8/16/24/31 vs frame 1 (`*.pose-motion.json` next to the blend).
  Executor `render frame=1 vs frame=16` produced front frames differing
  in 179,634/648,000 pixels — the timeline actually moves.
- **Honest availability on this Mac** (`openfigura backends`,
  `logs/00-backends.json`): blender, blender-mesh-tools, mia,
  native-motion, photo-paint, rigify available; pixal3d unavailable (no
  local runtime; Windows GPU node still unanswered by the user).
- **Studio parity** (L01): full inventory taken from the real 3DGenStudio
  3.5.3 sources — 95 MCP tools (12 groups), ~150 HTTP routes, 4 Python
  services (mesh-tools :8200, SkinTokens :8300, Kimodo :8400, MoCap :8401),
  procedural VFX/building/tree systems, cloud mesh APIs, editor UI. Matrix
  with per-feature status in `docs/2026-10-08-studio-parity-matrix.md`;
  nothing is marked reproduced without an OpenFigura command proving it.
- **Retopo hardening**: QuadriFlow returns CANCELLED on a generated
  (non-manifold) mesh — confirmed by a standalone probe (107,831 boundary
  edges survive holes_fill; still cancelled). The worker now welds, runs a
  Blender Voxel remesh (watertight shell) and only then attempts QuadriFlow,
  reporting per-object whether quading finished or the triangulated watertight
  result was kept. Real retry on the 95,881-tri model: pass in 1.64 s,
  240,052 watertight tris, one-way deviation max 0.0059 (log 12). 183 unit
  tests pass. `voxel_size` is validated before any subprocess.

- **Same-task main chain** (`mesh-chain`): `autorig` on the decimated scifi
  mesh passed MIA CPU — 52 joints, no manual coordinates, fit/skin/original-
  hash gates all enforced (log 13). The following `retarget` against the
  Mixamo clip **failed the contact gate** (insufficient clearance at frame 1
  on the left-hand chain; log 14), so no colliding animated model was
  delivered — the non-collision gate works but full-body non-intersection is
  still not achieved. `uv`/`collision` real runs also pass (logs 04, 10).

### 2026-10-08 (night) — L07 negative result quantified; UniMate surveyed

- Retarget contact gate now records `before_correction` crossings/clearance
  per frame. On the scifi MIA rig + Mixamo walk the *raw retarget* buries
  both hands in the thighs from frame 2 on (1,061–1,533 crossing triangles
  per side per frame, evidence `scifi-motion/stages/f42b87a8/.../contact-report.json`).
- The correction loop was rewritten three times (proximity steering,
  candidate-probe commit gate, depth-scaled magnitude + whole-arm away
  direction). **It does not converge for this depth** — every single-step
  candidate probe fails to reduce crossings, so the commit gate (correctly)
  rejects all moves. Local two-bone IK nudging is insufficient at
  1,000-triangle embedding depth; the failure and its data are preserved,
  not hidden. 184 unit tests pass (pure `pressure()` steering math is
  ast-tested without Blender).
- **UniMate** (SIGGRAPH Asia 2026, arXiv 2609.05415) cloned to
  `~/Desktop/Local/Opensource/UniMate` @ b78c780 and reviewed in depth:
  text→motion for arbitrary rigged skeletons with **no retarget step**
  (generation happens in the rig's own canonical frame). Code MIT,
  released checkpoints **CC BY-NC 4.0**; inference needs CUDA (torch
  2.5.1+cu124, py3.10, torch_geometric + `Motion` lib; bpy not needed
  for sampling); mesh driving runs through `blender -b` and reuses the
  asset's own skin weights with joint-order digests. The repo has **zero
  collision machinery** — which makes OpenFigura's regional contact gate
  the complementary verifier: generate N repetitions, gate-check all
  frames, deliver only clean samples. Pre-conditions recorded
  (≤71 joints — MIA 52 fits; duplicate bone names collapse; facing pair
  needs horizontal separation). Full findings:
  `docs/2026-10-08-unimate-review.md`; licence posture note added to
  `LICENSES.md`; integration entered as loop task L13 (blocked on user's
  NC-weights decision + a CUDA node).
- **UniMate adapter + standalone motion gate landed** (L13 code side):
  `backends/unimate.py` (capabilities probe reports verbatim missing
  runtime/checkpoint on this Mac — see `openfigura backends`),
  `preflight_rig()` enforces the upstream ingest invariants offline from the
  GLB JSON (joint budget ≤71, single root, duplicate-name collapse, skin
  present), `engine.animate()` requires `accept_nc_license=True` per call
  (CC BY-NC 4.0, recorded in the ledger) and NEVER ships a generator-
  certified result: every clip is re-imported and must pass
  `backends/motion_gate.py` before delivery; failing clips are quarantined.
  The gate worker is backend-independent — it drives the same
  `contact.evaluate`/`require_clear` as retarget. Mirrored in CLI
  (`openfigura animate`) and MCP (`figura_animate`) and the executor step
  table. Suite: **204 passed**, including two real-Blender gate verdicts on
  existing evidence: the bunny `model-animated.glb` PASSes
  (250 checked rows, min clearance 0.0053 ≥ margin 0.002) and the scifi
  rest-pose `model-autorig.glb` FAILS the same gate on sub-margin clearance
  — the standalone gate reproduces the verdicts the in-loop checker made,
  with no shared process state.
- **Multi-format export landed** (parity B-class #4): `openfigura export
  --format {glb,fbx,obj,stl,usd}` + MCP mirror + executor step. GLB path
  unchanged (stdlib); other formats convert the *verified snapshot* in an
  isolated Blender (`blender-formats` backend, operators probed live —
  USDZ is honestly reported absent on this build). Delivery folders carry
  the source GLB, the converted file, a machine report naming what each
  format drops, hashes for both, and the ledger records the conversion
  command/exit/wall. Real runs tonight: bunny animated GLB → FBX 2.83 MB
  carrying action `NativeRetargetIKContactTrial` (20,038 verts, textures
  embedded), plus OBJ/STL/USD all exit 0 with warnings
  (`~/Desktop/openfigura-3d-loop-2026-10-08/delivery-{fbx,obj,stl,usd}/`,
  logs 20). Suite: **211 passed**.
- **L04 first half landed: skeleton + skin transfer (`transfer_rig`)**, an
  original rest-pose nearest-triangle barycentric implementation (≤4
  influences, renormalised; no upstream code copied). Backend
  `blender-rig-transfer`, engine verb, executor step, CLI `transfer-rig`,
  MCP `figura_transfer_rig`. Verb invariants enforced in code: target must
  be static, output joint count must equal the source's, no fabricated
  animation clips, inputs hash-unchanged, overlapping-rest-pose guard
  refuses misaligned scales before writing anything. **Real run**: the MIA
  52-joint rig (bound to the 95,881-tri decimated mesh) transferred onto
  the original 905,193-vertex scifi high-poly — 0 unweighted vertices,
  median surface distance 0.0003, p95 0.0013 (log 22; Blender 5.2's
  `VertexGroup.add` now takes scalar weights only — first attempt failed
  fast, honest fail stage preserved). Deformation probe
  (`deformation-probe.json`): rotating `mixamorig:LeftLeg` 45° moves
  153,885/907,309 vertices (17%), max displacement 0.192 units — the
  "foreign" movers are foot-side chain and shared-weight thigh vertices,
  i.e. expected multi-influence skin behaviour, not leakage. Suite:
  **228 passed**. L04's other half (normal/AO bake high→low) is NOT yet
  implemented.
- Git hygiene side-quest, same evening: `~/.gitconfig` email typo
  (`reynonlds…`) corrected to `reynoldsworking@gmail.com`; all local
  branches filter-rewritten (author, committer **and Signed-off-by
  trailers**) with content-identical trees (verified by empty diff against
  `backup/*` tags); GitHub `main` force-pushed once with lease from the
  half-fixed noreply rewrite to the clean 25-commit gmail chain
  (`31b9b1e → 1e5d27a`), zero typo occurrences left in reachable history.

## 2026-10-09 overnight independent handoff review

- Reviewed `f354678`; reproduced delivery defects then fixed strict NC
  Boolean handling, declared/hashed annotation inputs and private copies,
  delayed motion publication, failed candidate quarantine, mandatory zero
  unweighted transfer evidence, OBJ/USD sidecars and per-asset bundles.
  Composite execution identity now includes the actual gate/format workers.
  Independent reviewer reran 23 focused tests with no remaining blocker
  in that scope. Full bare-core suite **283 passed in 31.63s** with
  `PYTHONPATH=src /Users/reynoldhu/Desktop/OpenFigura/.venv/bin/python -m pytest tests -q`
  in `/Users/reynoldhu/.codex/worktrees/openfigura-3d-loop`.
- Original CPU Cycles selected-to-active normal/AO/optional albedo baking
  implemented, with CLI/MCP/executor mirrors. Real sphere normal/AO and
  two-colour albedo proofs, UV/input hashes unchanged; no-UV and disjoint
  negatives refused. Real executor and MCP calls plus dependency-hashed
  OBJ/USD deliveries validated by `verify_integration.py`. All commands,
  reports and assets live at `~/Desktop/openfigura-review-2026-10-09/`.
  See `docs/baking.md` and `docs/2026-10-09-handoff-review.md`.
- **Correction to runtime availability:** existing Pixal Metal binary and
  weights discovered, local profile configured outside Git; real fresh
  golden semi-realistic xiaoman generate passed. `run_generate.py`,
  `generation-job.json`, `continue_generated.py`, `generated-followup.json`
  record generated ~947,962 tris, four-view renders, MIA CPU 52-joint
  structural/fit pass. This does not fix the older chibi wrist failure.
  Fresh retarget in `run_generated_motion.py` timed out at 600s; no new
  accepted animation. BaseColor has white eyes/lost pocket detail. The
  isolated `face-projection-trial/` restores some RGB but causes double
  mouth/jaw contours and view-dependent seams; not a promoted baseline.
- Real scifi bake high958,816→low95,881 tris at1024 produced all three maps
  in3.83s, but AO/albedo alpha-covered pixels only0.2867%, visually black
  with isolated dots: **not usable**, not evidence of preserved detail.
  UV diagnosis found39,501 islands, UV area0.00574% atlas; inherited UV
  before unwrap has41.732% area. Follow-up repair/bake remains in progress.
- Scifi upper-arm/whole-shoulder alternatives failed2mm contact margin;
  reports in `scifi-contact-trial/`. Region assignments include accessories
  and some hand vertices have body weights exceeding arm weights. UniMate
  is a hypothesis requiring gating, not a proven fix. Its preprocess now
  fails fast and driver uses selected Python/detected Blender directly;
  real smoke fails on missingloguru/torch/defaultenvironment, CUDA untested.
- A user-authorized30-minute thread heartbeat `openfigura-loop` continues
  unfinished work. STATE/TASKS record current jobs to prevent duplicate
  generation. All visual approvals pending; full Studio parity and full
  fine-character collision-safe chain remain incomplete.

### Same-night UV repair and real render correction

- Found the destructive step: original optimized scifi retained a UV atlas
  with summed area41.732%; old smart_project(.02) yielded39,501 islands and
  summed area0.00574%. All95,881 triangles were below half a texel at1024.
  Temporary connectivity weld and narrower repacking were tried on copies,
  still insufficient; no geometry-altering workaround promoted.
- `mesh uv` defaults toauto, retaining a technically valid existing atlas.
  Explicit preserve/unwrap/repack modes, resolution and pixel margin added;
  nonfinite/degenerate/out-of-unit/sparse atlas rejected before export with
  diagnostics. Area gates are heuristics, not nonoverlap or ray-hit proof;
  UDIM/multi-atlas support remains absent. Independent readonly review:
  9 UV tests pass, no overwrite/blocker found within this scope.
- Real protectedUV→three-map bake256 diagnostic then1024/16 samples pass.
  The1024 worker took9.17s; target UV and input source hashes unchanged.
  AO/albedo alpha coverage including8px margin92.440%, not ray coverage.
  Identical camera/sample8 before/after native renders inspected by root:
  black asset now restores armor/gold trim/skin color; geometry/animation
  problems remain. Evidence `~/Desktop/openfigura-review-2026-10-09/scifi-uv-trial/`
  (low-protected.mesh-report.json,bake-1024/{ledger,bake-report}.json,
  render-before/,render-after/). Visual approval pending.
- Real CLI bake also passed: `bake-cli.json` records argv/exit/output, in
  addition to earlier MCP/executor proofs. Latest full suite **292 passed
  in30.31s**, same worktree/PYTHONPATH/venv command as above.

### Fresh generated Xiaoman low-poly motion trial (negative)

- One fresh task `generated-low-motion-tasks/20261009-010752-8d43bb16`:
  optimize947,962→75,835tris/131,111verts(5.76s), retained/interpolated UV,
  three-map1024 bake with unchanged bake-stage targetUV/topology, MIA52joints
  (9.52s), then newly retargeted31-frame standard-run reference. No old
  bunny animation output was reused. Job `generated-low-motion.json` ends
  **fail**: frame4 insufficient2mm hand/body clearance; source hash unchanged.
  This lower-density chain finishes in~58s rather than the high-poly600s
  timeout, but it is not an accepted collision-free animation. Existing
  generated facial errors remain. Trial commands/logs/report are in the
  desktop evidence root; no repeated correction grid or relaxed margin.

### User-requested local artifact governance (2026-10-09)

- Moved10 desktop `openfigura-*` evidence batches to the primary checkout's
  `.local/runs/<original-batch-name>/`, with no permanent deletion. Before
  and after each atomic move, SHA256/size/symlink targets for1,919 files
  matched. `.local/catalog.json` lists original/new paths and verified
  status; `.local/manifests/` retains full per-batch inventories. Migration
  command `/Users/reynoldhu/Desktop/OpenFigura/.venv/bin/python /Users/reynoldhu/Desktop/OpenFigura/.local/migrate_evidence.py`
  exited0 (`MIGRATION_COMPLETE`). External runtimes, weights, user golden
  files and the OpenFigura checkout were not moved.
- `.local/` is gitignored; AGENTS/CONTRACT/currentSTATE now require all
  future tests to share this fixed root even from worktrees. Historical
  PROGRESS and evidence hash contents stay unchanged: use catalog relocation
  mapping for old absolute paths. Restoration instructions in
  `docs/local-artifacts.md`; no desktop aliases left behind.
- Additional visual correction: newly baked low Xiaoman static front frame
  shows severe black cracks/speckles. Root inspected that actual frame;
  the technical bake pass is **visually degraded**, not delivery-quality.
  Next independent diagnosis is map-isolated render ablation, not repeating
  the already failed retarget. Summary in the relocated review batch's
  `generated-low-motion-summary.json`; human approval remains pending.

### Map-isolated render ablation: refine the degradation attribution

- New fixed-root batch `.local/runs/2026-10-09-xiaoman-map-ablation/` is
  catalogued locally. Read-only sourceGLBs, same camera/CPU Cycles/samples8/
  seed1, variantsA–J with actual node-switch records. Original947k highH
  is smooth; optimized75k no-bakeA already cracked. ConstantclayI with all
  image connections removed still cracked; albedo-onlyC and no-metal/
  roughJ also cracked. Root viewed actualA/C/F/H/I/J PNGs.
- This rules out newly bakednormal/AO as the sole origin, and narrows the
  first degradation to optimization geometry/customnormals/shading. It
  does not yet distinguish holes, duplicate surfaces or normals. Original
  bad pupil/pocket appearance is a separate high-model issue.
- Standard importedglTF occlusiongroup has no CyclesSurface route: C andE
  equal; explicit diagnosticAO multiplyG darkens defects. Do not confuse
  that preview with ordinary BlenderAO shading. Next fix must start with
  the optimize-stage geometry/normal audit, not repeated same-map baking.
  Reports/node records/PNG stay in ignored batch; visual approval pending.

- Follow-up readonly topology audit in that samebatch: with explicit
  1e-6world-position clustering, boundaryedges high0→optimized84,873;
  baked retains84,873. Optimized duplicatefaces0; all source materials
  OPAQUE/alpha1. This confirms open geometry seams introduced during
  optimize, with possible additional normal/shading defects. Full summary,
  runtime/node records and21-file manifest catalogued locally; source
  hashes unchanged. No production fix or further bake retry yet.

## 2026-10-09 next heartbeat: private mesh inputs and seam trial

- Mesh engine now passes a private temporary snapshot, detects writes to
  it/source hashes, retains returned command/exit/time before validation,
  and quarantines failed normal-name GLB/Blend candidates. Two red tests
  reproduced source mutation and failure residue before fixes. Independent
  scope review found no blocker; focused mesh/frontend/UV30tests passed.
  Ledger preservation assertions added. Actual positive bunny/negative
  scifi motion-gate tests relocated to `.local/runs` (optional
  OPENFIGURA_TEST_RUNS override): with private-mesh tests **5 passed in21.29s**.
- Fresh exact-weld trial `.local/runs/2026-10-09-weld-optimize/` uses
  original high, raw Decimate baseline and dist0.0 merge→same .08 Decimate.
  Source hash unchanged; actual material/clay720×900samples8 frames reviewed
  by root show all-over cracks vanish. Clustered boundary edges84,873→422,
  triangles75,835→75,775; surviving cornerUV signatures unchanged, while
  weld removes770duplicate/degenerateface signatures. Exact weld caused no
  bbox movement; final max bbox delta0.00020856 is not Hausdorff error.
- This is **diagnostic improvement**, not watertight or delivery proof:
  source already has2,570nonmanifoldedges; welded candidate retains2,502
  and creates58duplicatefaces after Decimate. Strict production topology
  checks being implemented must reject that regression, not silently
  remove defects or relax safety. Original eye/pocket issues remain.

### Safe optimize implementation and independent review

- 已实现默认精确合并、严格 Boolean `weld_seams`、original/prepared/result
  拓扑计数及存活面位置/全部 UV/材质/绕序签名检查。干净封闭输入不能被预处理
  破坏；降面后边界、非流形、退化或重复面计数增加即拒绝，残留缺陷明确报告。
- 真实生产证据 `.local/runs/2026-10-09-optimize-tool-verify/`：带纹理闭合球体
  528→264 面，四类缺陷均0；开放平面保留4条边界。小满默认重复面0→58拒绝，
  关闭合并则边界0→84,873拒绝，均未发布GLB、输入hash未变。
- 复审后补了共享网格复制、RuntimeError诊断及有限数值检查。实际Blender会
  将原始NaN洗成普通数值，反证留档。因此导入前检查嵌入GLB的POSITION/
  TEXCOORD浮点base及sparse值和bounds/stride/alignment；压缩、外部/多buffer、
  非法容器明确拒绝。这是有限数值预检，不是完整glTF格式校验。
- `.local/runs/2026-10-09-optimize-review-verify/completion-summary.json`：
  共享球体实例真实通过；POSITION/UV NaN/Inf四例拒绝，无GLB，标准JSON诊断，
  五个输入hash不变。catalog通过锁追加，不改旧manifest。独立最终复审无剩余
  blocker，37项针对测试和额外签名检查通过；实现者全量331项通过，28.67秒。
  root提交前新一轮全量 **331 passed in 29.09s**，命令仍为worktree中
  `PYTHONPATH=src /Users/reynoldhu/Desktop/OpenFigura/.venv/bin/python -m pytest tests -q`。
- 仍无合格人物交付：诊断焊接渲染改善裂纹，但正规拓扑repair、脸部细节和
  接触动作未完成。下一步独立repair，明确UV/部件改变后再验降面、渲染、蒙皮
  与动作，不改碰撞阈值。
- 只读研究了本地3DGenStudio repair服务与CommunityLicense，没有复制代码或
  执行上游脚本。其通用路线区分保留UV和重建式修复，并报告前后计数。
  我们的修复必须按几何位置报告缺陷，不能仅拆顶点ID就声称重叠边已变流形。

## 2026-10-09 repair trials and attribute-preserving index kernel

- PyMeshLab2025.7.post1已在独立Python3.14 ARM64环境安装，官方wheel hash核对，
  headless CPU tetra及wedge UV smoke通过，许可证GPL-3.0。源码/二进制未打包，
  core环境未改；记录在`.local/runs/2026-10-09-pymeshlab-probe/`。
- 保守Blender试验删773面，仍2493非流形边/443边界，边界多为分叉/开放链。
  实际custom corner normals在重导出时改变，布尔has_custom_normals不足以证明
  保留；恢复后仍有量化误差。本试验不通过严格属性闸。
- 一次MeshLab删面生成可验证原face ID mask：删除5125面、面积0.11425%，
  非流形边2502→0，但边界443→7327、组件49→133、非流形顶点376→1868。
  322重叠面均相反绕序，288有UV冲突，不能称无害清理。原source SHA保持。
- 新内部`core.glb_faces.prune_faces`按原始face ID追加indices，完整原BIN前缀
  和原accessors/views/materials/images/nodes/scenes保持；不重编码UV/法线。
  TDD先missing-module，再实现8测；独立review发现悬空输出symlink问题，红测
  后修复，扩展15测，包括竞争发布、预算、metadata/未修改primitive和bounds。
  独立复审15passed、无剩余blocker。它不是正式repair工具，repair_complete
  始终false，预算默认1%，并保留未引用顶点/原index字节。
- 实际942837面诊断GLB与front render在
  `.local/runs/2026-10-09-glb-face-index-verify/`。root验证byte prefix/原属性引用
  和sourcehash，亲自看真实PNG；外观保留但仍为开放面候选。再执行正式optimize
  因duplicate0→22拒绝，未发布低模，没有松阈值或重新跑相同动作。
- Root全量 **346 passed in35.26s**（同worktree/PYTHONPATH/共享venv命令），
  diff check通过。三条修复路线均未正式达标，不再同族删面试错；下一步先做
  源薄层/壳结构与属性约束简化的架构比较。完整路径/限制见
  `docs/2026-10-09-repair-trials.md`，所有试验catalog登记且不改历史manifest。

## 2026-10-09 attribute-aware simplification and static pivot

- 外部官方gltfpack v1.3 ARM64、release digest/MIT许可已核对。原配置CPU0.3865s，
  947,962→87,494面，图像payload/nodes保留，但非流形2570→3263、重复322→926。
  官方代码表明UV误差不加-sv权重0，原试验不能称完整UV属性优化。
- 一次-sv新配置0.4454s，87,418面，非流形3257、重复930，边界仍0。root实看
  material/clay帧；仍局部瑕疵/细节损失。两配置均拒绝，未接入生产后端，不
  调阈值或重复ratio网格。详见gltfpack-plan，原模型hash均未变。
- 完成静态pivot新能力：原始BIN/旧nodes/mesh/material/UV/normal不重编码，
  精确解析默认场景实际引用顶点与层级变换；ground/center通过新增identity资产
  根+平移子节点实现，旋转锚点正确。单场景静态FLOAT三角GLB限制明确。
  CLI/MCP/execute共用engine，缓存包括共享container reader hash。
- 独立复审发现并TDD修复：失败report隔离、发布冲突竞争者保护、非法index
  byteStride拒绝、成功后的文件替换身份/hash核对。模型/报告预期SHA保持，
  输出建AssetRef前复核；owned dev/ino来自发布前临时handle，非竞争文件。
  最终独立复审62针对测试通过，无剩余blocker。
- `.local/runs/2026-10-09-studio-pivot-tool/`：真实CLI ground、MCP center、
  execute ground已验证。原BIN完全相同，原accessors/views/节点/材质/图像相同；
  ground最低Y=0、水平中心=0、center三轴中心=0。初verifier误读stage_result
  字段，continuation仅检查已有产物；复审后新tasks-review再次三接口实跑，
  api-proof-review.json及真实Blender front/render-review-ledger可查。root看实际
  frame无新增外观损坏；原白眼/口袋仍在，视觉认可pending。
- Root全量 **409 passed in30.48s**；同worktree/PYTHONPATH/venv测试命令，
  diff check通过。源模型、user golden、历史batch未覆盖；所有新产物固定.local。
  全模型精细度、可靠简化、碰撞安全人物和完整Studio仍未验收。

## 2026-10-09 original high model skin audit

- 无活动Blender/模型进程，未重复生成/MIA/旧IK。对原高模独立导入执行两侧
  手腕30°形变探针；698962顶点、947962三角、52骨、未赋权0不代表蒙皮正确。
  Left/Right腿髋主导顶点302/225个移动>2mm，真实前帧出现裤腿凸起。
- 6个具体顶点追溯原始神经weights：位置误差≤6.76e-8，top4归一化权重误差
  ≤2.98e-8。样本指尖权重52%–54%与腿骨混合已存在神经预测，不是绑定/
  导出新引入。不是对所有微小串权重或全网格语义的结论。
- 三脚本真实退出0；audit内部wall8.58s、CyclesCPU8samples，root看三张PNG。
  批次`.local/runs/2026-10-09-high-skin-audit/`，ledger/manifest/catalog记录；
  源hash保持，没有修改原权重/碰撞区域/阈值，没有交付动画。visual pending。
  详见docs/2026-10-09-high-skin-audit.md。产品代码未变，本轮不重复全量测试；
  上轮409passed仅作为既有结果。下一步先手/裤腿区域约束和skin质量检查。

## 2026-10-09 surface-distance skin constraints trial

- 原高模/原神经权重的精确位置表面图CPU试验退出0、2.305s；没有模型编辑。
  输入顶点顺序严格与native吻合，图471071顶点/1418702边/1连通分量。单分量
  本身不证明局部手裤融合。Left/Right手腿混合点693/537，多数更近手种子；
  神经>98%置信度不能当正确语义，故未接入自动权重修正。
- 原rig中标出左手旁样本红球，以BlenderCPU16samples真实768×768正/侧/斜
  裁景，退出0，root看图确认红标在裤面旁。某例表面更近手种子，因此直接
  shortest-path判区域有风险。Right局部视觉尚未确认，没把主导骨名当语义真值。
- 产物`.local/runs/2026-10-09-geodesic-skin-trial/`，graph/crop脚本、报告、
  距离数组、日志与三帧有ledger/manifest/catalog；原高模与rig SHA保持。
  未修改原权重/碰撞区域/阈值，无动画交付、visual pending。产品代码未变，
  不重跑全量；下一步质量报告及原图/UV材质辅助种子审核。详见同名docs文档。

## 2026-10-09 UV color skin diagnostic candidate

- 一次UV颜色伪种子诊断与权重候选：原主导标签保留，腿髋顶点>2mm计数
  302→38、225→30。但768同相机原/候选腕部近景仍有裤面尖刺，root看图
  拒绝生产接入；颜色不是语义真值，未运行collision gate，没有动画交付。
- 选择1045实际改1044，另1个原top4无手权重；独立verify重新导入及打开blend
  检查positions/loopindices/UVhash/材质引用相同，无集合外变化、未赋权0，
  权重和误差≤1.49e-7。不能据此声称全属性payload/custom normals字节相同。
- 首候选脚本NPZ反复读取被TERM结束143，日志/原脚本保留；改一次加载后
  wall9.522s。首次verify选择等于变化数断言失败，Blender却exit0，记录为fail；
  no-op查明后最终verification成功，失败证据保留。未重复模型推理。
- 批次`.local/runs/2026-10-09-uv-skin-trial/`有ledger/manifest/catalog、诊断
  blend、全身3帧及4近景。source high/rig hash保持，visual pending。产品代码
  未变不重复全量测试；详见同名文档。下一步skin质量工具，非同色阈值网格。

## 2026-10-09 read-only skin quality kernel

- 新增core.skin_quality.analyze_weights只读stdlib内核：显式不重叠骨族/配对，
  流式逐顶点权重，数值坏值/未赋权/和异常/未知骨/族质量混合与有限样本。
  assessment只有unavailable/invalid/suspicious/no_flagged_conflicts；永不宣称
  skin/collision accepted。不是完整skin-check verb，三入口和形变尚未接入。
- TDD初缺module红测；实现后浮点精确相等测试失败，改为approx检查数值，
  不舍入生产结果。独立review发现超大整数未捕获OverflowError，4红测后
  修复，并明确坏行跳过范围与覆盖计数。复审32passed，无剩余blocker。
- 真实原rig GLB的JOINTS_0/WEIGHTS_0数据698962顶点：同侧手/腿族混合
  Left671、Right527，跨侧0，报告suspicious，源hash保持。exact-layout本地
  验证脚本不是通用GLB解析支持。复审前/后报告、脚本、日志保留，未跑新动画。
- Root全量 **441 passed in29.66s**；PYTHONPATH=src、主仓库venv执行，
  diff check通过。批次`.local/runs/2026-10-09-skin-quality-kernel/`已manifest/
  catalog登记，source与kernel哈希及命令在ledger，visual pending。完整范围和
  接续解析/engine/CLI/MCP/execute/形变步骤见docs/skin-quality.md。

## 2026-10-09 skin-check tool and strict GLB reader

- skin-check已从内核接为engine/CLI/MCP/execute统一入口。报告status pass表示
  操作完成，assessment仍可suspicious/invalid；skin_quality_accepted及
  collision_checked始终false，没有自动修正或动作交付。
- GLB2/asset2.0、单嵌入BIN，所有skin-bearing节点逐primitive读取正确局部
  joint映射。支持连续多sets、UINT8/16 joints、FLOAT/normalized UINT8/16
  weights，counts/stride/alignment/bounds检查；sparse/compressed/external/
  GPU instancing拒绝。重复坏值不被聚合掩盖；不宣称bind矩阵/形变支持。
- parser TDD多轮红绿，最终65 fixture tests；engine12测试包含输入隔离、
  竞争发布、替换保护、不可冒称接受、声明输入及缓存。规格审查109对应
  最终用例范围，前版99通过；质量最终77parser/engine passed，无blocker。
- 真实高模三入口报告均698962顶点、同侧混合671/527、suspicious，源SHA
  保持。初harness tuple config违背JSON约定，退出1，CLI/MCP产物保留；
  continuation从JSON读取数组完成execute，最终strict parser核对报告一致。
  没有重置任务/重跑生成/绑定/旧动作，没新增Blender视觉或碰撞证据。
- Root全量 **518 passed in31.57s**；diff check通过，命令/代码hash/产物
  在`.local/runs/2026-10-09-skin-check-tool/`及catalog。docs/skin-quality.md
  更新真实支持范围；下一步固定形变与近景。全3D验收、人物蒙皮仍未通过。

## 2026-10-09 fixed-pose skin-probe and actual Blender replay

- 新blender-skin-probe backend/worker、engine、CLI/MCP/execute及registry完成。
  单rest armature、显式骨/轴/角度/原正权重并集追踪，原标签/掩码冻结；
  输出rest/full/closeup、位移峰值/分位数/样本与CONSTANT孤立时间轴blend。
  标记皆为诊断，skin/collision acceptance false；2mm位移不是碰撞闸。
- Backend TDD42、engine8用例：坏config/坏report/输入修改/未声明输出/父目录
  symlink越界反例。独立spec/quality审查提出父目录越界和索引域metadata，
  红→绿修复；最终focused50passed，无blocker。报告标明导入Blender mesh本地
  索引；非rawGLB accessor。严格validator/metadata新合成smoke真Blender通过。
- 原高模两腕30°通过execute得到7文件：第一次13.39s worker已加载时取景
  修复落地；旧证据不改，冻结新worker/hash阶段13.82s复验。root看768两张
  closeup，两侧裤面仍明显撕裂。跟踪union392405点、位移>.0024703/4561点，
  包含正常手部微弱腿权重；不叫这么多个裤料错误，不与旧dominant计数混用。
- Independent真实blend重开，frames[1,2,3,1,3,2]乱序：rest位置hash两次相同，
  posed样本误差≤1.49e-8。review-playback.json保存实际argv/stdout/exit0/
  hash。证明本诊断时间轴可重放，非全身动作/碰撞验收。保存camera为rest范围，
  极端形变可能裁切；PNG full使用姿态边界。visual pending。
- Root全量 **568 passed in33.76s**；diff check通过。主仓库批次
  `.local/runs/2026-10-09-skin-probe-tool/`，source保持、manifest/catalog登记。
  更新docs/skin-quality.md和STATE；后续回到语义分界/蒙皮候选，不能只减
  数字或重标区域掩盖现高模缺陷。精细人物/可靠低模/碰撞/完整Studio未完成。

## 2026-10-09 triangle strain localization

- 不重复生成/绑定/IK或UV阈值网格，对既有真实skin-probe blend frames1/2/3
  读取原三角面，筛rest边>1e-6、stretch>10且growth>.002世界单位。
  左112/右83面，最大比值19.4458/18.1803；raw samples保留顶点原权重、
  rest/posed坐标和三边长。编号属于Blender imported mesh，不是GLB accessor。
- root看4张真实768CPU16sample红色overlay rest/posed帧，定位指尖旁裤面
  撕裂；原mesh不修改，红覆盖不是修复，也不能证明手裤几何融合。尚需
  UV/语义核对这些面及邻接区域，不能直接删面/切边或按主导骨改标签。
- strain/render两命令exit0，原blend SHA前后保持；批次
  `.local/runs/2026-10-09-skin-strain-audit/`有ledger/manifest/catalog。
  生产代码未变，不重复568既有tests；模型/skin/collision仍未通过，visual pending。

## 2026-10-09 face reconstruction open-source research

- 用户要求找脸部细节还原方案。官方repo/README/license核对FLAME2023 Open、
  MediaPipe/3DDFA、HRN、NextFace、FaceVerse、DetailGen3D、DECA/MICA/
  INFERNO与LAM；结论、来源和实施验证见face-reconstruction-research文档。
- 重要区别：FLAME2023 Open独立许可允许商用，旧FLAME/DECA/MICA研究限制
  不解除；FLAME_PyTorch根MIT与文件头授权声明不一致，不能直接拷贝默认集成。
  LAM weights NC/Gaussian非网格；HRN BFM资产许可单独核查，CUDA实现；
  DetailGen官方load_mesh无条件.cuda，不能只看CPU分支宣称Mac可用。
- 本地既有photo-paint投射已恢复瞳孔RGB但旧候选仍双嘴/侧缝，后续需要
  landmark/visibility/faceROI约束，不原样重复旧试验。拟合模板与材质分别验证。
  新人脸模型未下载/安装/推理，未承诺画面改善或显存下限，生产代码/源资产未变。

## 2026-10-09 (late) — full-body detail audit + head-ROI projection for stylized characters

- User acceptance question: does a full-body character keep face and clothing
  detail? Evidence rendered from the 10-09 xiaoman high-poly
  (`xiaoman-generated-high.glb`, 947,962 tris, facing 180):
  **clothing passes** (collar/piping/buttons/pocket legible in close crop),
  **face fails** (eyes are blank spheres — the documented Pixal3D eye defect
  plus atlas-share dilution). Composite:
  `.local/runs/2026-10-09-xiaoman-detail-review/front-facing180-full-face-clothing.png`.
- MediaPipe cannot fix stylized faces (xiaoman detects zero faces — proven
  earlier today), so `head_roi` landed as the geometry path: project the
  model's top-Z head band through the calibrated generation view
  (`photo_paint.project`, reused upstream), convex-hull it (pure, tested
  monotone-chain with degenerate guard), rasterise to an ROI mask. Verb +
  executor step + CLI + MCP mirrors; real-data proof on the scifi bust +
  its `.svviews`: 29,246 band vertices → 36-point hull → 16.23% coverage,
  overlay visually confirms helmet+ horns captured
  (`/tmp/headroi-task/overlay.png` during session).
- A real xiaoman regeneration is running on this Mac (pixal3d available,
  task `.local/runs/2026-10-09-xiaoman-detail-review/tasks/xiaoman-regen`)
  to feed head-ROI → refine-texture end-to-end; result recorded below when
  it finishes. Suite: **591 passed**.

- **End-to-end face refinement delivered** (same session, same task):
  real pixal3d regeneration completed in **966.56 s** (faster than the
  27-min precedent; 45 MB GLB + `.svviews` calibrated single view).
  Chain: `render front --facing 180` (before) → `head_roi` (83,127 band
  vertices, 11.9% coverage) → `refine-texture --roi-mask head-roi.png`
  (5.96 s, atlas trust>0.5 = 0.2136) → `render` refined (after). Same
  camera/samples/seed both renders. Face close-up: blank white eyes and
  smeared brows BEFORE vs **irises, pupils and clean brow strokes AFTER**;
  hair strands and the hairpin also gained definition.
  Evidence: `.local/runs/2026-10-09-xiaoman-detail-review/face-before-after.png`
  + task ledger `tasks/xiaoman-regen/provenance.json`. `visual_approval`
  remains pending — this is the user's call.

## 2026-10-09 (late) — MediaPipe face-ROI chain landed (CPU, real evidence)

- `backends/face_align.py` (id `mediapipe-face`): MediaPipe Tasks
  FaceLandmarker, code+model Apache-2.0; model is user-fetched, never
  committed, SHA-256 pinned (`64184e22…`) and written into every ledger
  entry. Heavy imports stay inside methods — `openfigura backends` never
  loads TFLite. Honest capability notes: realistic frontal faces only.
- Engine verbs `face_landmarks` / `face_mask` + executor steps + CLI
  (`face-landmarks`, `face-mask`) + MCP mirrors. Zero-face inputs are
  recorded `status: no-face` and raise — never silently retried.
  Mask = ordered FACE_OVAL loop rasterised (pure, unit-tested
  expand/clip logic), coverage recorded as a number.
- Real run (this Mac, CPU): golden `head-sculpt` → 478 landmarks
  (blendshapes on), mask coverage 0.2419, and a human-checkable overlay
  at `~/Desktop/openfigura-3d-loop-2026-10-08/face-line/face-overlay-preview.png`
  — points sit on brows/iris/lips, the oval excludes ears/neck/hair.
  Negative cases are also real: `xiaoman-front`, `hoodie-side`,
  `dark-knight` detect zero faces (stylized/profile) — recorded, not
  hidden. The mask is a drop-in `--roi-mask` for the existing
  refine-texture path; the double-mouth before/after needs a calibrated
  camera set and is the next step, not yet claimed.
- Environment facts: `mediapipe==1.1.0` installs and runs on this
  Python 3.14/arm64 venv (legacy `solutions` API removed; Tasks API +
  fetched .task used). Suite: **587 passed** (includes the other
  session's bake/pivot/skin-probe steps discovered during wiring —
  my `_backend_for` patch initially missed because upstream text had
  changed; caught by the failing executor test, not by eye).

## 2026-10-09 upstream-first code import and automation disabled

- 用户明确关闭loop，automation_update确认openfigura-loop状态PAUSED，保留既有
  配置；不再定时触发，不代表最终3D验收完成。STATE已记录仅按手动请求推进。
- FaceVerseV4、3DDFA_V2、HRN、NextFace、FLAME_PyTorch源码克隆完成到桌面
  Local/Opensource，DetailGen已有clone原样保留。逐repo commit在本地clones.json。
  MediaPipe稀疏clone已核对脸部Python/C++/graph源码与LICENSE，另记mediapipe-clone.json。
  FLAME实现许可冲突/其他NC预测器不默认迁入；weights与code分别核验。
- FaceVerseV4 commit19c67cc4：先完整28文件复制到vendor并逐文件SHA核对，再
  保留19上游文件、9文件按原相对路径移到主仓库.local/runs/2026-10-09-face-code-import/
  removed。模型/眼嘴/投影/法线/光照、network和Sim3DR CPU源码及三份MIT保留；
  原clone也保留。只有删eager network import的一行接线变更，算法未重写。
- 实际已有可选CPU运行时torch2.1.2执行原上游五个旋转/眼旋转/投影/法线函数
  smoke通过，无模型weights。Sim3DR未编译、照片→头部生成未验证，不做视觉
  改善声明。AGENTS和docs/engineering/upstream-reuse.md确立先复用后删减守则。
- Root全量 **571 passed in36.76s**；初wheel no-build-isolation缺setuptools退出2
  保留日志，隔离build成功，不改变基础venv。wheel内19文件哈希/三许可证/SOURCE/
  native源码核对通过。复审找到全局lib/忽略四源码问题，窄例外修复后确认入Git。
  最终复审无blocker。源包/许可/恢复路径记录third_party/faceverse-v4。

## 2026-10-09 (night) — complex-character audit: silver-scarf & dark-knight

- Same full chain on two harder golden inputs (preflight ok → real pixal3d
  generate → head_roi → refine-texture → before/after renders), evidence
  `.local/runs/2026-10-09-complex-characters/`:
  silver-scarf generated in 1056 s, dark-knight in 1420 s (both pass,
  ledgers in each task's provenance.json).
- Close-range orthographic detail shots (head/torso/legs × 2 characters,
  `details/*.png`, reproducible via `detail_shots.py`): the knight's gold
  filigree, layered pauldrons and belt hardware survive close-up; the
  grandmother's wrinkles, brow strokes, earrings and scarf fringe survive;
  known blemish recorded honestly — slight dark smudging at her lash line.
- Tooling lessons recorded: `blender file.glb` CLI args load as .blend
  ("Unable to load the file") — GUI opens must use `--python open_model.py --`
  with scene-clear + importer + view_all (script saved in the evidence dir);
  the default-scene cube occludes imported models unless cleared first.
- Visual approval remains the user's call; no quality claim is made beyond
  the recorded renders.

## 2026-10-09 — first human visual approvals issued

- User reviewed the textured Material-Preview models in Blender GUI and the
  face before/after evidence. Verdicts recorded verbatim, scope stated:
  - xiaoman head-ROI face refinement: 「看着不错」→ face-refinement chain
    visually approved for the Q-version xiaoman case.
  - silver-scarf & dark-knight complex characters: 「质量还可以」then
    「很好」on textured display → modeling quality visually approved for
    these two cases at whole-body + close-up detail level.
- These are `visual_approval: approved` for exactly the named cases; they
  do not generalize to unseen inputs, and known blemishes (silver-scarf
  lash-line smudging) remain documented above.

## 2026-10-09 (late) — step-2 landscape research (decomposition / motion / expression)

- New doc `docs/2026-10-09-decomposition-motion-expression-research.md`
  with per-claim verification levels. Key verified facts: PartCrafter is
  MIT and already cloned (inference needs CUDA ≥8GB); MediaPipe's 52 ARKit
  blendshapes are already flowing through our `face_landmarks` output;
  stylized faces (Q-xiaoman) defeat the blendshape route for the same
  detection reason already recorded; SMPL-X-based motion models stay out
  as default backends (research-tilted license).
- Unverifiable tonight (GitHub API rate-limited + page gateway failing —
  confirmed channel problem, not repo absence): HoloPart, LAM, ViTO,
  GaussianAvatars licenses. Marked `[知]` in the doc, must re-check before
  any integration claim.
- Execution order agreed with the ledger: CPU-side blendshape report tool
  → FLAME 2023 Open minimal fit validation → GPU queue (PartCrafter →
  per-part rig → UniMate → gate).

## 2026-10-09 (late) — expression report tool live; FLAME gate mapped

- `face_expression_report` (verb + executor step + CLI + MCP): ranks the 52
  ARKit blendshape scores already captured by `face_landmarks` into a
  durable ledgered report; adds no inference. Real run on head-sculpt:
  mouthPucker 0.73, eyeSquintLeft 0.66, eyeLookUp ~0.3 — matches the
  sculpted expression. Evidence `.local/runs/2026-10-09-expression/`.
  Suite: **594 passed**.
- FLAME 2023 Open download is registration-gated (HTTP 404 on the direct
  model URL; license page confirms CC terms) — recorded as a user action
  item, not silently worked around.
- Ungated alternative confirmed from local review records: MPFB2 /
  MakeHuman ecosystem is code GPLv3 + assets CC0 and FLAME-compatible;
  the local asset subset lacks expression target files, so the next CPU
  step is fetching MakeHuman expression targets (no account needed) and
  building the MediaPipe-blendshape → CC0-expression-base → Blender
  shape-keys bridge.

## 2026-10-10 — CC0 expression-base acquisition (naming problem dissolved)

- Fetched MakeHuman Community functional packs faceunits01 + visemes02
  (per-target metadata **CC0**, author Mika Suominen, "Autogenerated ARKit
  faceunit"); hashes pinned in `third_party/makehuman-faceunits/README.md`,
  zips live outside git under the runtimes folder.
- **51/52 name-exact match** against MediaPipe blendshape channels from the
  real head-sculpt run (only `_neutral` absent — not an expression). The
  feared ARKit↔MakeHuman mapping table is unnecessary.
- `backends/makehuman_targets.py`: strict ASCII target parser (rejects
  malformed, tolerates zero-delta neutral files like viseme_sil), pack
  loader with hash verification + per-target license, coverage reporter
  preserving original spelling. MPFB2 (GPLv3) is NOT linked — data-only.
- Suite: **599 passed**. Next (not yet done): hm08 base-mesh correspondence
  + delta transfer onto character meshes + Blender shape-key writer.

## 2026-10-10 — expression field math verified; registration is the blocker

- hm08 base mesh (19,158 verts, CC0 repo license) carries the faceunits
  with correct anatomy: eyeBlink y=7.3 above mouthSmile 6.9 above jawOpen
  6.8; jawOpen mean 0.84 cm / max 3.87 cm — sane magnitudes.
- Axis-aligned bbox registration onto the stylized silver-scarf character
  FAILED as measured: jawOpen moved 250/721,075 verts at height-fraction
  0.71 (chest, not jaw); eyeBlinkLeft moved zero. Stylized proportions do
  not align with hm08 by bbox. The half-written worker was deleted rather
  than shipped misaligned; pure field math (load/densify/KD-nearest/
  falloff/compose) stays with tests. Suite: **603 passed**.
- Concrete next path (documented in research doc §7): render character
  front → MediaPipe 2D landmarks → depth-unproject head anchors →
  similarity-fit hm08 head subset → re-run this same acceptance check
  (moved verts must cluster at jaw band, height-fraction > 0.85).

## 2026-10-10 (late) — CPU expression transfer PROVEN end-to-end

- The registration path sketched yesterday now runs: render records its own
  orthographic camera (`camera.json` from blender.py), MediaPipe detects on
  the *rendered* silver-scarf character (478 landmarks, 52 blendshapes),
  anchors come from CC0 target centroids (base) + back-projected landmarks
  (character), Umeyama similarity fit (scale 0.165 — face-to-face, not
  body-to-body, as stylized proportions require).
- Two real bugs caught by evidence, not by eye: delta vectors must be
  rotated+scaled by the fit (first attempt moved 25% of body height — the
  crumpled-mesh render), and the glTF importer dedups vertices (721,075 →
  713,386) so the nearest-neighbor map must be computed against imported
  geometry (pure-numpy brute force inside Blender; scipy stays out).
- Acceptance gate passed numerically: jawOpen field concentrates at
  height-fraction 0.76-0.94 (was chest/0.71 with bbox alignment); max
  composed offset 0.049 units (5.5% of body height). Visual proof
  `expression-before-after.png`: neutral vs jawOpen 0.6 + smile 0.8 —
  mouth opens, corners lift, cheeks wrinkle, body/hair/scarf untouched.
  Pure CPU, ~2 min per transfer. `visual_approval` pending as always.
- Repo side: `expression_register.py` (camera basis, pixel projection,
  character anchors, Umeyama, landmark indices) with 6 new unit tests;
  face_landmarks now accepts render/ paths and records the true relative
  path. Suite: **609 passed**. Productionizing as a verb + shape-key
  writer (morph targets instead of baked displacement) is next.

## 2026-10-10 (late) — expression transfer productionized as verbs with morph verification

- `expression_align` verb: render-landmark registration with a built-in
  acceptance gate (jawOpen field must reach mean height-fraction ≥ 0.75 on
  the character's head band) — refuses and records otherwise. Real run on
  silver-scarf: scale 0.165, rms 0.048, acceptance 0.841/196,321 verts.
- `expressions` verb + `blender-expressions` backend + shape-key worker:
  writes ARKit-named morph targets (real, individually scrubable in any
  DCC), weights from the photo's blendshape scores, then verifies the
  exported GLB carries exactly the expected morph count and names before
  pass. Real run: **12 morphs** (mouthSmile L/R 0.84/0.86, eyeSquint,
  eyeBlink, browDown, …), 152 s, pure CPU.
- Evidence `morphs-before-after.png`: smile visible (wider mouth, raised
  cheeks, narrowed eyes), body/hair/scarf untouched. A first attempt failed
  on a missing `gltf_document` import *after* the worker had run — the
  ledger recorded the fail honestly; fixed, prior output preserved as
  `attempt1-*`, clean rerun passed. Suite: **615 passed**.
- Known limits on record: face-anchored similarity fit only (no non-rigid
  warp); Q-version stylization still defeats MediaPipe upstream; morph
  weights are applied at export and re-rendered through the importer.

## 2026-10-10 (night) — bake chain real run, morph intensity sweep, Windows guide

- **Bake (L04 second half) real run**: 958,816-tri scifi high-poly baked onto
  the 95,881-tri optimized low-poly through the executor `bake` step
  (stage 675768a5): 1024² normal + AO in 5.69 s, UV hash preserved,
  bounds-overlap guard passed. Maps verified non-degenerate: normal map
  224,548 unique colours / 24.3% flat (background), AO spans 0–255.
  First attempt died honestly on a path mistake (executor outputs live in
  stages/, not artifacts/) — recorded, corrected via refs.
- **Morph intensity sweep** (visual A/B for the user): same 12 ARKit morphs
  at intensity 0.4 vs 1.0 vs neutral — face-crop pixels changed vs neutral:
  6,062 → 18,789, monotonic as weights should be.
  `morph-intensity-sweep.png`.
- **Windows GPU guide** `docs/windows-gpu-run-guide.md`: two-env setup
  (figura CLI + pinned UniMate py3.10 env), the three OPENFIGURA_UNIMATE_*
  variables, animate flow incl. the review stop, PartCrafter manual recipe
  with a `partcrafter-out/<character>/ + meta.json` ingest contract for the
  future adapter, bring-back list, NC licence red lines, and an explicit
  unverified checklist — first real Windows log beats ten pages of plan.

## 2026-10-31 — inspect triangle counting: non-indexed primitives + malformed index sources

- **Fix (branch `fix-inspect-nonindexed-triangles`, unpushed)**: `inspect_glb`
  previously reported 0 triangles for non-indexed primitives (valid glTF;
  printability already handled them) and silently 0 for malformed index
  sources. Now: non-indexed primitives count POSITION vertices in triples;
  an index count not divisible by 3 counts floored and is flagged in
  `problems`; an out-of-range index accessor is flagged. Behavior note:
  flagged files now fail inspection, so the export gate (which refuses
  assets with inspection problems) refuses malformed-index files —
  previously they exported with `ok: true` and 0 triangles. Indexed
  well-formed behavior unchanged.
- **Tests**: new `tests/test_inspect.py` (5 tests, reusing
  `test_printability.write_glb`): indexed quad 2, non-indexed quad 2,
  mixed 4, malformed 7-index → 2 + flagged + not ok, out-of-range
  accessor → 0 + flagged + not ok.
- **Proof**: `.venv/bin/python -m pytest tests -q` → **657 passed,
  6 skipped** (baseline before this change was 652 passed; +5 are the new
  tests), 9.10 s, pure CPU, no GPU/weights. Verified on VM (no Blender,
  no backends).
- **Not done**: no push (branch only, awaiting owner review); real-model
  validation still needs a generated GLB from the Windows machine (repo
  holds no GLBs by design).

## 2026-10-31 — inspect texture references: dangling refs flagged, not a crash

- **Fix (branch `fix-inspect-bad-texture-refs`, unpushed, not on main)**:
  `inspect_glb`'s texture lookup raised `KeyError`/`IndexError` out of the
  call when a material referenced a texture with no `textures` array, an
  out-of-range texture index, or an out-of-range image source — crashing
  the scorecard/export path instead of failing closed. Now the lookup is
  guarded and the file reports
  `unreadable baseColorTexture texture reference` in `problems`
  (`ok: false`); well-formed texture references are unchanged, and a
  material with no texture reference still reports `None`, not a problem.
- **Tests**: 3 new tests in `tests/test_inspect.py` (missing `textures`
  array, out-of-range texture index, out-of-range image source), each
  asserting the problem string and `ok: false` instead of an exception.
- **Proof**: `.venv/bin/python -m pytest tests/test_inspect.py -q` →
  8 passed; full `.venv/bin/python -m pytest tests -q` → **660 passed,
  6 skipped**, 9.64 s, pure CPU, no GPU/weights. Verified on VM.
- **Not done**: no push (branch only, awaiting owner review); same
  real-model caveat as above — no generated GLB in the repo to try this
  against.

### Mac weight-study-01 · three existing rig round trips

Evidence under .local/runs/weight-study-01, registered locally. See repos.txt
for 11 source revisions (SkinTokens reused), paths and inputs.sha256 for the
three Blender sources, requirements.txt for the isolated environment.
From repo root export B=$PWD/.local/runs/weight-study-01 and
S=$HOME/Desktop/Local/Opensource. Use tools/weight_study/README.md with a
fresh batch for extraction, solve and Blender evaluation. Logs in
{bunny,scifi,xiaoman}.{log,solve,render,frames}. Upstream smoke.py on
$B/removed/meshes recovered 256 constant weights from 16 matches (smoke.log).
WorkBench original / nearest / inpaint 90-degree stretched-face counts
0/9213/2763, 10996/12581/7603, 196/196/176 for Xiaoman, scifi, bunny.
See report.json, comparison.mp4, outputs.sha256. Reference weight L1 increased
on scifi and bunny. Scifi has 21152 fallback vertices. Visible failures.
No collision gate change or acceptance, visual approval pending.

$B/env/bin/python $B/cube.py sampled 8192 points and normals per character
(cube2.out). DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib MPLCONFIGDIR=$B/mpl
$B/env/bin/python $B/probes.py produced default GarmentCode tee/ (8 panels,
16 stitches, garment2.out). Initial dependency failures in cube.out and
garment.out resolved by fpsample and psutil. No garment fitting or neural
generation. CubePart has a CPU marching cubes fallback, but full checkpoints
and memory use remain unverified on 16 GB. AniGen example.py calls pipeline.cuda
and CUBVH has NC components. HoloPart scripts/inference_holopart.py expects
segmented geometry and CUDA. TRELLIS.2 example.py, SkinTokens demo.py,
Hunyuan3D-Part XPart/demo.py and SAM body estimator use CUDA. Puppeteer
animation/model.py defaults to cuda:0. No third-party weights redistributed.
Only MIT weight code imported. MediaPipe detection misclassified as generation
caused one conformance failure (tests.log), corrected to postprocess.
.venv/bin/python -m pytest tests -q passed 732 tests (tests2.log).

### layers-01 · split and hidden-surface diagnostic, rejected

Run tools/layer_study/README.md with B=.local/runs/weight-study-01 and
fresh output D. Evidence in .local/runs/layers-01, inputs.sha256 rechecked,
plan.md, v1 *.png normal inset failure, v2/*.log proxy volume checks,
v2/*/verify.log, full.json, report.json, v2/comparison.mp4, outputs.sha256.
Blender 5.2.2, 204 source/outfit/proxy/combined renders, decoded 102 movie
frames with reverse playback. Reopened all three saved blends. Every one
of 17 poses per case had BVH overlaps. Long-outfit prior fails at cuffs
and fragmented armour. Hidden proxy is closed at rest but disconnected
from exposed regions. No generative completion, no visual approval.

### mac-parts-01 · P3-SAM CPU and HoloPart Metal · rejected

Mac real-model experiment. Follow tools/mac_parts/README.md. Local evidence
.local/runs/mac-parts-01 (catalogued), source and weights hash manifests,
versions.txt, cpu-test.log (2.86e-6 max sparse/dense error), p3b.log,
dense/p3.log, enc2.log, bunny.enc, scifi.enc, complete.log, finish.log,
guard.log, report.json, dense/{comparison,filtered}.mp4. Existing Blender
rigs used without manual repairs. First weight and dependency probes failed,
resumed downloads verified against all four LFS digests. Machine sleep affected
wall time, so do not treat the logged durations as speed benchmarks.
Local checkout copies retain notices. See prepare.py for the Mac patch steps.
No model weights or upstream trees included in the distributable tool.

49,152 samples and 144 prompts yielded 12/3/13 parts on Xiaoman/scifi/bunny.
All 28 were processed with 12 diffusion steps and dense 64^3 decoding. All
closed by edge test, yet many fragments. Blender reopened all raw outputs.
Cross-part BVH contacts 17/17, 0/17, 17/17, respectively. Scifi geometry loss
invalidates the apparent zero. Screening kept 0/12, 0/3 and 5/13. All others
use original segmented geometry in filtered movie only. No artistic approval.

### mac-parts-02 · input visibility versus compute budget · rejected

Follow tools/mac_parts/README.md exterior study. Batch .local/runs/mac-parts-02
contains raw.log, visibility.log, visible.log, run.log, smooth.log, report.json,
steps.png, exterior.png, fixed.mp4 and outputs.sha256. Original inputs and
weights rechecked. Raw 12/64 shirt reproduced original faces and vertices.
12/25/50 steps produced 103/111/113 components. Raw 128 cubed produced 471.
Exterior-only 64 cubed gave 10 shirt and 6 trouser components. Only bunny
part 11 passed geometry at both exterior resolutions. Original P3 pieces stay
elsewhere. Blender 17 raised-arm poses, changed parts only, identical 128 cubed
geometry. Frame 17 doubled-edge strain counts with absolute increase >0.2%
height fell from 429 to 0 for Xiaoman, 156 to 112 bunny, 1837 to 748 scifi.
All had BVH intersections including seam contacts on every frame. No release.

### mac-parts-03 · local caps on original materials · rejected
Follow tools/mac_parts/README.md local cut closure. Evidence under .local/runs/mac-parts-03
in seams.log, caps.log, *.guard.log, guard/*/stats.json, guard/comparison.mp4,
outputs.sha256 and report.json. First pass contact counts used triangle indices
for source polygons, superseded by polygon-aware retest. Across 17 poses no retained
cap crossings with non-neighbour source surfaces. Xiaoman 63 new triangles,
20342 to 20239 open edges. Bunny 101, 948 to 841. Maximum pose errors below
2.4e-7. High-boundary scifi rejected before capping. No full collision or art approval.

### cloth-01 · Xiaoman secondary motion diagnostic, rejected
See tools/cloth_study/README.md for command sequence. .local/runs/cloth-01
contains raw run and relative/ settled-offset correction, solver.json,
relative/stats.json, relative/comparison.mp4, relative/motion.blend and PC2s.
64 frames at 24 fps, 3 variants. Mesh Cache coordinates checked after reopening.
Sleeve and hem cages only, no trouser dynamics. All methods had high-resolution
contacts with the body approximation on all 64 frames. Underarm gaps persist.

### cloth-02 · five-section garment dynamics · rejected
Follow tools/cloth_study/README.md trial.sh twice with separate outputs.
Evidence .local/runs/cloth-02/report.json, comparison.mp4, detail.mp4,
soft/comparison.mp4. Run detail.py then ffmpeg -framerate 12 -i detail-%02d.png
-pix_fmt yuv420p detail.mp4 in batch directory for the slow close-ups.
All 64 playback frames checked against PC2. Both trouser sections combined
had zero high mesh vs estimated body crossings. Shirt and sleeves still
intersected on all frames. Soft settings led to unstable sleeve 8, 33 low
mesh contact frames versus 19. No release or visual approval.

### body-first-01 · MPFB diagnostic only
Run tools/body_first/README.md. .local/runs/body-first-01/v2/base.blend,
game/base.glb, comparison.mp4, godot3.log, view.log and evidence.sha256.
53 bones, 96 poses at 24 fps, Blender front/side and Godot Metal captures.
First shape-key pass detached hair. Initial textured import crashed in Godot
(godot.log). Deferred loading and flat materials verified, exact crash cause
unisolated. Root height corrected. Template identity, wrist boundaries and
foot sliding remain unresolved. No clothes or visual acceptance.

### body-first-02 · frontal reference on MPFB rig
See tools/body_first/README.md identity commands. .local/runs/body-first-02
contains landmarks.json, evidence.sha256, face.png, angle.png, check.log,
export.log, game/base.glb and comparison.mp4. Godot Metal 96 frames, 53 bones,
4 seconds. Blender exporter retained top four joint influences. Side hair seam,
partially obscured flower, wrist/neck material borders and template proportions
remain. No independent outfit, foot lock or face rig. Visual approval pending.

### body-first-03 · proportions and separate accessory
Run tools/body_first/README.md fit study. Batch .local/runs/body-first-03
contains sweep.json, fitted.json, transfer.log, check.log, game/base.glb and
comparison.mp4. 3/8 upright-reference measurements at three sizes. Five-frame
Mixamo motion smoke only. MPFB rendered in Godot Metal for 96 frames. Ankle
span .2981 to .1580, shoulder span .2691 to .2109. Hair and face projection
still template specific. No walking contact or clothing acceptance.

### body-first-04 · shared frontal adapter
See tools/body_first/README.md shared portrait trial. .local/runs/body-first-04
report.json, comparison.mp4, evidence.sha256, */check.log, */portrait.png.
Two MPFB A runs with identical options, different cutouts. Godot Metal 96 frames
each, 95 distinct, 53 bones. Forehead and mouth projection seams persist.
Same short bob geometry, no coat or scarf. Dark-knight rejected at eye-region
validation. Exporter limited skin influences to four. No art approval.

### body-first-05 · new rigged MPFB geometry, two configured profiles
See tools/body_first/README.md parametric comparison. .local/runs/body-first-05
auto/report.json, auto/geometry.png, auto/comparison.mp4, retrieval.json,
auto/*/recipe.json and evidence.sha256. From empty Blender scene using external
MPFB2 services. Explicit young/senior body and head presets. Two-style hair
selection reproduced preset choices across three sizes. Six other cases
rejected. Godot 96 frames each, 53 bones. Original clothes absent. Template
topology shared, no hair dynamics, no art acceptance or collision certification.

### body-first-06 · wardrobe fitting rejected
Run tools/body_first/README.md wardrobe diagnostic. Evidence .local/runs/body-first-06
report.json, */contacts.json, */check.log, comparison.mp4, evidence.sha256.
Two MPFB profiles, 96 Godot frames each. Separate skinned shirt, coat, sleeves,
trousers and scarf trials. Body overlaps from frame 1 on both, including all
96 frames on main garments. Squat failures and rigid hems. No cloth or approval.

### body-first-07 · garment pose correctives (rejected)
Reproduce per tools/body_first/README.md. Under .local/runs/body-first-07
see report.json, comparison.mp4, preview-81.png and {young,senior}/check_fit.log.
Blender BVH body/garment polygon pairs across 96 frames changed from
34630 to 20812 and 88299 to 25223 (includes footwear and seam contacts).
Neither case has a clean frame. No layer-to-layer or continuous test.
First export in split/ left independent clips and failed the playback check.
After packing, Godot played 53 bones and passed 96 weight checks on 5 and 8
meshes respectively. The visible knee breakthrough improved in the squat.
Cloth remains stiff. No visual approval or generalization to unseen motion.

### body-first-08 · new motion and drape (rejected)
Run tools/body_first/README.md body-first-08. Outputs in .local/runs/body-first-08
include report.json, comparison.mp4 (96 frames, 4 s), per-case raw/dynamic
contacts.json, layers.json and dynamic/morph.log. Blender/Godot commands
exited 0. Incorrect arm axes and earlier drape trials isolated locally.
The same solver baked torsion, bow and knee lift on two rigs. New patterns
and dynamics together reduced outer/trouser pairs 2341→932 and 1448→0,
scarf tails/coat 13047→0. All frames retain body contacts. Dark edges
under the bowing shirt and stiff folds persist. Visual approval pending.

### body-first-09 · Blender Skills adaptation (rejected)
Repro in tools/body_first/README.md. Blender and Godot exited 0. See
.local/runs/body-first-09/report.json, comparison.mp4, preview-49.png
and dynamic/settle.json in each case. Against 08 dynamic, 96 frames:
shirt/trouser pairs 932→0. Coat/trousers and coat/tails remain zero.
Body totals 24667→24361 and 71156→70934 with 34 and 31 worse frames.
Both retain contacts every frame. Last five stationary steps peaked at
4.6023 mm and 0.0007 mm respectively. Face sampling fixed layer counts
but did not remove the shirt oscillation. v1-v3 preserved. No visual approval.

### body-first-10 · cloth-repair (rejected)
See tools/body_first/README.md, .local/runs/body-first-10/report.json,
cli.json, mcp.json, comparison.mp4 and hem.mp4. CLI young and MCP stdio
senior processed dynamic copies. Blender reimport and Godot playback
exit 0, 96 frames at 24 fps per case. Motion-independent contact direction
and small-motion hold suppression reduced initial five-frame peak from
4.60475 mm to zero on the young fixture. Frozen input can suppress real
sub-2mm changes. Full pipeline vs prior solver 23853→17994 and 69824→21907
body pairs, not penetration depth. All frames retain contacts. Right
trouser/coat overlap persists frames 76–85. Unrelated grid/sphere fixture
156→0. First MCP client assertion used an outdated property and was
corrected and rerun. pytest -q tests passed 735. Unscoped discovery also
collected two external bpy/torch scripts and failed imports. No art approval.

### head-restore-01 · rejected appearance experiment
Use tools/body_first/head_compare.sh with exported T, D (fresh), Q (body-first-10),
G (golden cases), PY and YOUNG_GLB/SENIOR_GLB (source paths in report.json).
Reused previously generated models. A donor head cut left broken neck geometry.
The retained whole-mesh experiment uses a normalized frontal projection, fixed
eye search band and two bones. Godot unlit vertex color preview vs prior lit
static frame is a design comparison only. The jaw recolor trial contaminated
hair and is excluded. Side texture, expression, full rig and contacts unresolved.
See .local/runs/head-restore-01/head.mp4 and compare-001.png.

### head-restore-02 · same-angle color diagnostic
See tools/body_first/README.md and .local/runs/head-restore-02/head.mp4.
Godot unlit, 96 frames each. head_audit.py verified unchanged geometry,
skinning, animation streams and silhouettes. Rejected overly smoothed
test3. Final preview reduces jaw discoloration, still shows a visible
patch beneath the ear and a crown seam. No visual approval.

### head-restore-03 · lit face diagnostic
Blender profile and Godot dual 96-frame renders completed. See tools/body_first/README.md and .local/runs/head-restore-03/report.json. Frame 25 sampled rigid head residual below 0.001 mm. Curved eye surface and lip alignment only. Two-bone test, no likeness acceptance.

### chibi-replay-01 · original Q reference

OpenFigura CLI re-ran Pixal3D on the previously extracted front PNG
(b0c0486f…), seed 42, 1024, 8192 token budget, 2048 atlas, matte off.
1644.85 s Metal. See .local/runs/chibi-replay-01/generate.json and
fresh/provenance.json. The archive and new GLB differ in the generated
timestamp only. All 48,758,124 binary bytes match. Reused the original
Cycles scene script on the new mesh. Original front, side and face RGB
frames reproduced exactly. See tools/body_first/chibi_replay.md.

First pilot assigned arm weights to the trouser hem. Removed leakage before
binding the new mesh. Final file contains a seven-joint upper-body greeting
with anchored legs. Blender motion.json covers 97 sample times including
loop closure, clearance.json covers distal arm vs head only. Godot stdio
check loaded the GLB, measured a 4 s clip and zero elbow loop error.
Visual review pending. Original sole artifact and eye texture retained.

### fullbody-01 · two high-resolution meshes, rejected for delivery

The CLI bound chibi-replay-01/fresh/artifacts/model.glb. MCP stdio bound
the archived silver-scarf-face2/model-refined.glb. No pixels or UVs were
repainted. See docs/fullbody-preview.md and .local/runs/fullbody-01 for
the two ledgers, Blender scenes, raw sampled audit and Godot import logs.
Original and bound triangle corner streams compared exactly. Both GLBs
imported in Godot with 19 joints and a 5-second animation. Forearm loop
error was zero. The silver-scarf split duplicates 1,230 vertices and
can expose unfinished hidden areas. First trial had 19/120 and 69/120
contact frames. Final results are 0/120 and 62/120 for the same 11 pair
categories. Labels are recomputed from the skin for each run. Maximum
number of edges above double length in one frame was 5,935 and 3,664.
No candidate was promoted. pytest -q tests returned 738 passed.

### fullbody-02 · diagnostics on two people and new armored bipeds

Local run root .local/runs/fullbody-02. No source mesh, golden image or
prior ledger replaced. Two transparent original designs, prompts.txt,
scout.png and titan.png. The Metal runs use Pixal single view, 1024,
seed 42, max-tokens 8192, atlas 2048 and matte off. The characters use
the same static GLBs as fullbody-01. CLI fullbody defaults to humanoid.
Use --profile armor on a standing biped with visible limb separation.
See docs/fullbody-preview.md for scope.

The y5 branch confines additional weight diffusion to the upper body on
open stances. On the chibi reference the maximum stretched-edge count
falls from 5,935 to 3,441 over 120 frames. Frame 66 falls to 3,350.
Zero tested intersections. An earlier global diffusion trial introduced
six frames of head/trunk intersection. The new mesh still has a shared
sole sliver. The two feet are connected below 2% height. Reject.

Silver scarf p4 adds 8,256 triangles over 11 paired seam loops.
Single-use edges went from 2,151 to 0, overused edges from 2,869 to
3,181. Sampled contact frames fell from 62 to 15 but total overlapping
triangle pairs rose from 1,266 to 6,791, including 3,519 at frame 0.
Regions and triangle counts change with binding. This is no evidence
of reduced penetration. Reject. See human-ab.mp4 for matched views.

Light armor scout9 compared with scout on the same 941,264-triangle
source changed from 9 contact frames to zero and peak doubled edges
from 60 to zero. Peak squat floor offset fell from 6.03% of height
to below 0.001%. Needs review. The source visor lost detail and the
single skinned shell still flexes. See before-after.png. All three
animated GLBs imported into Godot with 19 bones, 5 s and zero elbow
loop error. The visual comparisons are offline Blender Cycles renders.

The 959,618-triangle heavy armor run took 3,026 seconds on the local
Metal runtime. Initial result in titan/ shows the hand lifting the
hip plates (45 sampled intersection frames and 21,802 doubled edges
at peak). Graph analysis found separate limbs below the shoulder,
despite their overlapping in the frontal projection. titan2/ corrected
the ownership via elbow components but introduced severe gait contacts.
titan3/ uses measured shoulder abduction (12.64 degrees) to clear
the plates. Gait contacts fell from 40 frames to zero. titan4/ distributes
hip rotation over the lateral skirt. There were still 17 frames of
head vs trunk contact and peak doubled edges of 3,469.

titan5/ ran through figura_fullbody over MCP stdio. A high collar limits
head/neck articulation to 37.15% of the default, with unchanged squat
and lift amplitudes relative to the earlier armor tests. Zero sampled
intersections. Rejected for stretch (walk 1, squat 3,469, raise 0).
The final solver independently reproduced the four selected GLBs byte
for byte from the static high meshes (replay.py, solver-replay.log).
No per-character control points, manual modeling or case-name lookup
in the solver. The comparison script alone labels the named cases.
See selection.json, report.json and the raw task diagnostics in the
batch. Peak resting render mean absolute RGB difference across cases
was 0.1872 or less on a 0–255 scale, measured over the full frame.
This does not measure fidelity to the input illustration.

First test pass under load hit a 10-second Studio /api/system socket
timeout. Individual retry passed without changing the timeout once
the renderer was idle. Full-suite reruns passed (tests2.log, then
tests-final.log with the new graph test). No approval or promotion.

The additional concurrent suite run in verified.log reproduced the same
Studio timeout (743 passed, 1 failed). Without Blender rendering the final
suite passed all 744 in 75.98 s (idle-suite.log). The load-sensitive
probe remains unresolved. Final Godot import of titan5 measured 19 bones,
5 seconds and zero elbow loop error. ffprobe and ffmpeg decode checks
confirmed 120 frames in each of comparison.mp4, armor-ab.mp4 and
human-ab.mp4. The paired renders show the original motion against the
full revised binding and motion constraints. They do not isolate the
effect of just the graph change. At frame 102 the original heavy armor
has zero tested contacts despite 21,802 doubled edges. Both counts are
zero at that frame in titan5.

### Agent tool release · agent-release-01

The CLI and stdio MCP are the supported entry points. Retired the bundled
HTTP workbench, its endpoints, client-specific preview state, browser
assets and associated tests. The legacy /api/system timeout above applies
to that retired interface. Existing task folders remain readable.
The material-plan operation returns validated shader values. It makes no
Blender edits. The Skill and runnable client live in the source checkout.

Evidence in .local/runs/agent-release-01 on the primary checkout:

- python -m pytest -q tests/test_agent_handoff.py initially failed 10
  checks. Task.create now claims a fresh folder atomically and refuses
  duplicate names or nested paths. Missing reference files no longer
  consume a name. A design lock now blocks dry-run readiness as well as
  real generation. The stage executor records failures to claim a folder.
- python -m pytest -q tests returned 750 passed on Python 3.14 (full.log).
  A clean Python 3.12 dev install initially lacked NumPy (minimal.log).
  The dev extra now includes fullbody. Retested an index-only checkout
  using python -m pytest -q -rs tests, 749 passed and 1 skipped because
  optional MediaPipe was absent (index-tests.log).
- uv build --wheel, then install in a fresh Python 3.12 environment.
  Base install ran preflight and material-plan. With mcp and fullbody
  extras, python examples/agent_preview.py golden/cases/xiaoman-front/input.png
  --out <batch>/tasks found 44 tools, staged a new reference and returned
  executed=false (wheel.log). The exercise used stdio and no LLM or inference.
- The README uses selected review images from fullbody-02. armor.gif
  is a 12 fps preview encoded from armor-ab frames with FFmpeg. The 120
  diagnostic samples and all original assets remain in the local batch.
  No approval was granted. Old per-character prototypes, failed template
  trials and historical references to local study scripts are research
  records. Only selected regression helpers accompany the supported tools.

To recover the local UI experiments, see archive.json and removed/ in
agent-release-01. Copy chosen files to their original relative paths in
a separate checkout of 1630fcd. The full pre-edit wardrobe study notes are
in removed/tools/body_first-notes.md. Archived material stays outside Git.

### face-material-01 · lower-face motion and material evidence

The source mesh for silver scarf has the same SHA-256 as fullbody-02/p4.
Using X=.local/runs/face-material-01 and the archived task GLB, run
openfigura fullbody "$X/tasks/senior" and the scene recipe in
docs/fullbody-preview.md. Inspect after/result.json and after/motion.blend.
The binder now uses the forward depth step at the jaw when the estimate
from silhouette width lands too high. It does not repaint or reshape the face.
Rebinding the chibi control reproduced the original motion GLB exactly
(young.json). Generalization beyond the supported stance is unverified.

Blender probe.py and probe-all.py on fullbody-02/p4 and after/motion.blend
compare evaluated vertices against the rest-to-pose transform of Head.
The measurement fixture uses 1,502 lower-face vertices in a fixed box
chosen on the original mesh. It is outside the binding code. On frame 66,
median vertical drift changed from -1.949% to -0.000039% of standing height.
Maximum 3D residual over all 120 frames went from 2.8134% to 0.1162%.
See face.png, squat.mp4 (before left, after right), after/motion.mp4 and
after/godot.log. A 19-bone 5-second import has zero elbow loop error.
The production audit on new weights reports 5 intersection frames. The
independent fixed.sh rerun uses the same original triangle membership on
both meshes. With those original regions the count went from 15 to 14,
with 6,791 versus 6,788 overlapping triangle pairs. Stretch peak remains
3,664 and delivery stays rejected. Visual approval pending.

Local DMS source pin and license references are in LICENSES.md. The original
clone is under Local/Opensource/ml-dms-dataset and an unmodified source
snapshot is in X/upstream. The separately installed checkpoint is outside
Git. CPU runs via openfigura material-probe TASK --vision on four tasks
produced front/side masks, reports and counts in tasks/*/diagnostics.
The earlier opaque-background pilot is excluded from the measurements.
Check materials.png and report.json. Repeated via client.py over MCP on
senior and titan, matching foreground class counts. No automatic assignment
of rigid, hair, skin or cloth behavior. The PBR channel medians from the
final material-probe pass match the four vision reports. Test evidence
in final.log, python -m pytest -q tests, 758 passed on this Mac.

### face-tone-01 · masked reference seam

Source is the original silver-scarf-face2 model.glb, transforms, input
and face ROI. The earlier face-material-01/after binding is the motion
control. See .local/runs/face-tone-01/packed for Blender frame 66 with
gray material, unlit base color and lit views. The hard forehead step
was already visible in the projected base color. Original and clay
controls lacked the step. The source mask was binary. The earlier
light/ and v1/ previews used mismatched alpha handling for loose PNGs.
The packed controls and final full GLB imports supersede those previews.

Run rebuild.sh in the batch with Z set to the batch, X to face-material-01,
E to the original artifacts and T to tools/body_first. Uses refine-texture
--tone local, then fullbody on model-refined.glb and the same fixed Blender
views. replay.py verified raw MCP output matches the previous GLB hash,
and local MCP matches the CLI hash. verify.py compared all protected
buffer views including geometry, skin, UVs and the animation. The full
audit hash also matched. The original collision and stretch failures stand.
Godot loaded 19 bones, 5 seconds, zero elbow loop error (godot.log).

At frame 66 in a fixed frontal forehead crop x=[209,268), y=[148,167)
of the 480-square render, median per-column maximum vertical RGB distance
fell from 31.78 to 8.77 in 8-bit code values. This local edge metric
cannot measure likeness. Eyelid artifacts remain. See comparison.png,
diagnosis.png, squat.mp4 (43 frames, 24 fps), verified/motion.blend,
verified/motion.glb and report.json. Visual approval pending. Local
python -m pytest -q tests returned 762 passed in suite.log.

## face-precision-01 · Single-capture portrait and animated game pack trial

Evidence root `.local/runs/face-precision-01/`, indexed locally. Source
`2026-10-17-face-ab/tasks/silver-scarf-face2`. Reused the existing static
model and original 1664 × 2496 input. No new geometry generation. Replay
in a fresh output directory with the environment of `rebuild.sh` and
`replay.py`. CLI refine-texture --tone portrait --portrait-source with
the calibrated view and mask and the MCP equivalent produced identical
SHA-256 d2cd1d2eb887467df7863a04f3a44912d6f979b81866540d4b4664ed8ba648d1.
The initial rejected alignment lives in failed-01. The eye anchor now
compares lid outlines to each other and allows off-centre pupils. ECC
0.9992 measures same-frame registration only. Eye contour offsets were
(-5.62, 2.90) and (3.81, 4.66) pixels in the calibrated frame.

Blender re-import, fixed light, frame 66. See history.png (raw, local,
portrait), comparison.png, squat.mp4 (43 frames, 24 fps), verified/motion.blend,
verified/motion.glb and report.json generated with boards.sh and verify.py.
The previous forehead patch vertical RGB p95 was 27.85 raw, 8.66 local,
8.77 portrait. The new pass keeps smoother shading than raw, with a slight
regression from local. Oblique eyelid fold remains. No independent eyeballs.
No change to the prior motion audit hash or effective skin weights. The new
writer cleared 586080 unused joint indices. Node validator/check.cjs using
Khronos 2.0.0-dev.3.10 on verified/motion.glb reported 0 errors, 0 warnings,
4 infos and 6 hints. Old report truncated after 50 issues. Godot 4.7.2
fullbody_check.gd read 19 bones and a 5 s loop. Blender sampled 121 times,
including the duplicate endpoint. Intersections at 0,1,2,118,119 and the
repeated 120. 3664 peak doubled edges. Fullbody rejected.

Tested external meshoptimizer gltfpack 1.3.0 with keep_animation_sampling
enabled and no topology overrides. Commands openpack.sh, mid.sh, trials.sh,
compact.sh. Files game-pack*/provenance.json, lod*/audit.json, budget.png.
The raw 996820 triangle GLB weighs 93382672 bytes. At 844110 triangles,
43666336 bytes, the topology comparison passed but sampled peak doubled
edges rose to 3844. The 154080 triangle variant passed Khronos and Godot,
but duplicate faces rose from 321 to 858, non-manifold edges from 4059 to
4635 and maximum edge extension from 1.01% to 3.15% of height. Quarantined.
The middle trial also failed topology. Blender imported 844062 and 153934
triangles for the two illustrated reductions. Use actual imported counts
for deformation checks. Never inherit mechanical approval across packing.
Only the GLB counts are used for disk budget comparisons. See all.log for
`.venv/bin/python -m pytest -q tests` (767 passed), targeted.log for 39
focused tests. No Unity or Unreal test, commercial clearance or visual approval.

Control with simplification disabled (`compact.sh`, `compact-check.sh`)
produced 996628 GLB triangles, 49247672 bytes and a clean validator report.
The imported geometry still had 5 collision frames and peaked at 4048 doubled
edges. Keep this diagnostic separate from the original. The local trial
directory game-pack-lossless names the experiment only. Output is not lossless.

## game-p0-01 · Articulated eyes and motion-conditioned scans

Local batch `.local/runs/game-p0-01`. Input scans are the static GLBs
from `fullbody-02/tasks/young/artifacts/model.glb` and
`face-precision-01/senior/artifacts/model-refined.glb`. No regeneration or
manual face edit. Run `openfigura fullbody TASK --finish` in a fresh task
with the scan staged as model.glb. See final.sh, retry.sh and mcp_replay.py.
Use young-fixed.json and senior-fixed.json as the final results. The earlier
senior CLI invocation recorded an audit script hash before the eye audit
was added. The subsequent stdio MCP replay with the final worker reproduced
the exact GLB. The fresh reports and report.py verify worker, source, audit
and rendered candidate hashes. confirm.log records
matching original body animation buffers and both original image streams.

Manifold 4.0.0 Mesh properties kept UV/normal/weight data. The existing
print pipeline drops skin and UV. The local RobustSkinWeightsTransferCode
a60263c17f38625b98a62bea09c91f61f7b865f0 needs a donor. These scans have
none. Forma 7da841b8813e06082d213ae7520047cfb543ee15 uses kit-specific lash
indices. Used existing UV rasterization with OpenCV contours, generated
globe and morph strips, and a Numba weight projection on the sampled clip.
No kit or foreign source copied. Initial collapsed socket layers are recorded
in young.json and senior.json. review-young/eyes-bvh.json shows why a
vertex-radius check alone missed globe crossings. Keep those negative trials.

| Measured result | Xiaoman | Silver scarf |
| --- | ---: | ---: |
| Body overused edges, before to after | 6527 to 0 | 3181 to 0 |
| Body collapsed edges, before to after | 124 to 0 | 196 to 0 |
| Body open edges | 0 to 0 | 0 to 0 |
| Body contact frames, 120 + loop sample | 0 to 0 | 5 to 0 |
| Peak doubled edges | 3441 to 0 | 3664 to 0 |
| Largest audited edge ratio after | 1.820 | 1.823 |
| Globe versus lid frames with contact | 0 | 0 |
| Total GLB triangles including eyes | 1010742 | 1036022 |

Rechecked the old young base via before-audit.py in Blender, old-young/audit.json.
Senior base SHA matched face-precision-01/verified/motion.glb. Each finished
body was sampled in Blender 121 times against 11 pairs in both current
and frozen pre-conditioning labels on the repaired topology. Both were
clear, including the endpoint. Four eye pairs tested separately. No guarantee
for subframes, mixed faces, upper arms, socket contact, adjacent parts, other
clips or cloth folds. The sleeve rest offset changes silhouette. The garment
still bends with the legs. Rims and eye shading need art review. No new LOD,
quad retopology, facial performance rig, Unity or Unreal acceptance.

See review-fixed/ and review-senior/ for motion.blend, motion.glb, render.log,
eye-track.json, validator.json and godot.log. Commands compare.sh,
review-fixed.sh, encode.py and godot/play.gd. Godot 4.7.2 observed 19 bones,
5 seconds, 6 degree gaze, 9 frames with all four lids closed and zero elbow
loop error. Khronos validator reported zero errors and warnings. See
face.mp4 (16 samples from 42 frames, half speed) and body.mp4 (40 distinct
time samples at 8 Hz, encoded at 24 fps over 5 seconds). Left base, right
finished. Same scene with objects horizontally separated. Human approval
pending. `.venv/bin/python -m pytest -q tests` returned 774 passed in
all-final.log using the optional character dependencies.

## eye-source-01 · Original eye appearance

Correction to game-p0-01. The prior globe was painted with a fixed brown
palette and two hard-coded highlights. The original image was never sampled
by that globe. Its mechanical checks did not demonstrate fidelity.

Local batch `.local/runs/eye-source-01/`. Replay via run.sh on copies of
the existing chibi-replay-01/fresh and face-precision-01/senior task inputs,
ledgers and static models. No new generation. The Q character is linked to
input-front.png (b0c0486f…), not the tall golden case named xiaoman-front.
The elder is linked to the portrait refinement input (ac8de223…). The
preflight warning on the opaque elder image was retained. Only local eye
samples were used from that image. Reference contours and coordinates are in
young-result.json and senior-result.json. Existing OpenCV and photo-paint
APIs locate the two regions, separate iris samples from lashes and project
source colours onto the visible globe. No new upstream files or weights.

Use movie.sh, close.py and sheets.py to reproduce before/after Blender
renders. source-before-after.png columns show the original crop, game-p0-01
and new render. blink.mp4 compares old to new using 18 rendered time samples
in a 42-frame interval at half speed. Frame 72 is a separate oblique review.
verify.py checked output hashes, original body animation and atlas buffers,
the validator reports and Godot logs. Both runs had zero detected contacts
in both body partitions and four eye pairs across the sampled clip, zero
peak doubled edges and nine fully closed frames observed by Godot. Bare
control via openfigura fullbody bare --finish preserved the embedded eyes
without extra nodes or lid animation. Eye contacts are null there. See
report.json. 780 tests passed with .venv/bin/python -m pytest -q tests
in tests.log. Visual approval remains pending. Eye contours, inferred
sclera, lid closure and skin transition remain approximate. Colour, depth,
expression and the rest of the face have no validated identity guarantee.

## eye-source-02 · Moving the sampled lash with the upper lid

Local evidence in `.local/runs/eye-source-02/`. Reused the two static
models, provenance and original inputs from the same tasks as eye-source-01.
No generation or manual retouch. Both preflights passed, with the opaque
background warning retained for the elder. Run `bash "$H/run.sh"` on fresh
copies via the two CLI invocations in that script. H is the batch directory,
R the runs root, O the installed openfigura CLI, S face-precision-01,
G game-p0-01, F eye-source-01, T tools/body_first and B src/openfigura/backends.
Use absolute paths. Preserve the existing evidence and ledgers.

The early angled pilot exposed a strip of globe beyond the outer lid
(parts.png). The closed-eye material isolation in closed.png showed the
stationary triangle on the original mesh. V6 still had a detached dark
fragment. The final socket pass checks dark coverage, depth and lateral
span before recessing a raised wing. Both young eyes triggered this rule,
neither elder eye did. The lid surface now follows each source stroke
across 97 samples. Suppressing the extra reflection on the globe preserves
the sampled iris shading under this renderer. Results are lighting dependent.

Run movie.sh and sheets.py with before/ copied from eye-source-01/after.
The intermediate comparison is source-before-after.png and blink.mp4.
Run compare.sh and fullclip.sh for the original fixed eye baseline from
game-p0-01. The latter reuses 18 prior same-camera time samples per case
and version and renders the 24 missing frames with fill.py. compare.mp4
shows the first 42 frames at 24 fps and repeats at half speed. Reviewed
reference-first-current.png, first-current-23.png and first-current-72.png.
`ffmpeg -v error -i "$H/compare.mp4" -f null -` decoded successfully.

Run measure.py and verify.py with .venv/bin/python. appearance.json compares
the open frontal eye neighbourhood over a rectangle 0.52 times the eye
spacing wide and one original dark contour high, centred per eye using
the original reference centres and render camera. Mean absolute RGB channel
error averaged across eyes in 8-bit units for fixed, eye-source-01 and
eye-source-02 respectively was 44.64, 35.72, 29.02 for young and 47.05,
35.92, 26.95 for senior. This diagnostic includes eyelid skin, lighting and
registration error. It cannot measure expression or identity.

report.json checks the linked image, tool and GLB hashes, unchanged atlas
and body animation buffers against the run's base, plus both Blender audits.
121 integer samples per clip. Zero reported contact frames for both body
partitions and the globe/lid tests. Zero doubled edges and zero reported
open, overused or collapsed body edges. Godot recorded nine fully closed
frames per character. glTF validator reported zero errors and warnings,
with four unused accessor notices on senior. `.venv/bin/python -m pytest -q
tests` gave 782 passes in tests.log. Visual approval pending. Small dark
traces near the young hairline and a round lid transition remain. The elder
has softer lower lid wrinkles than the source. The depth adjustment can
affect hair or create internal overlaps. Globe versus socket and subframe
contacts are outside the audit. No production topology claim.

## eye-source-03 · Socket shading, measured skin detail and two new subjects

Batch `.local/runs/eye-source-03/` is D. Keep the earlier eye-source-02
batch as H and face-precision-01 as S. Use the absolute checkout paths to
src/openfigura/backends (B), tools/body_first (T) and .venv/bin/openfigura (O).
The prior code baseline was pushed as 90d5c2b. No golden promotion.
Replays require fresh copies since the CLI protects output files.

- Reused the two baseline tasks with the original inputs. See replay.sh,
  verify-original.sh and original-replay.log. Both final GLBs matched the
  earlier local candidates byte for byte after adding the new detection
  and depth cases. Inspect blink.mp4 and reference.png. At frame 23 the
  90th percentile of grayscale gradient magnitude over the upper and lower
  parts of a fixed elliptical annulus in the chibi close-up fell from
  4.92 to 2.69. Half blink at frame 22 changed from 5.10 to 3.20. See
  board.py and young-diagnostics.json. This proxy only measures local edges.
  Forehead shadow and a lower corner mark remain. The elder gained local
  texture contrast on 767 vertices including the lower lid and smile folds.
  The original smile geometry and atlas were retained by the finishing pass.
- Two new original character images, maker.png and mentor.png, passed
  preflight with asymmetry advisories. The elder baseline retained its
  opaque background warning. generate.sh ran Pixal3D with Metal, 1024,
  4096 tokens and 2048 atlas. See maker-gen.json (1172.42 seconds) and
  mentor-gen.json (898.79 seconds). Both first runs using 90d5c2b on these
  fresh scans failed to find an eye pair. See prepare_new.sh and *-old.json.
  generalization.mp4 uses the corresponding rigged base.glb on the left.
  There is no animated eyelid baseline on those two scans. The new subjects
  were used during development, so the results are regression examples.
- The whole-image landmark attempt missed mentor. A bounded upper crop
  recovered the face and kept the original camera coordinate system.
  See land.sh, portrait.sh, mentor-roi-landmarks.json and mentor-portrait.json
  (ECC 0.99974). Mentor used model-refined.glb for the final fullbody run.
  Its comparison includes a separate portrait treatment. Maker portrait
  failed with Ambiguous eye contour in maker-portrait.log. The final maker
  fullbody input is the original generated model.glb. No forced run.
  Wearable-looking lid boundaries on maker and visible temple transitions
  on mentor remain unresolved. The alternate roughness probes mat1 and
  mat2 changed the glint without removing the outline. No such override
  is included. The wider globe experiment v3 exposed sclera and was rejected.
- Commands for the new characters were `bash "$D/revalidate.sh" NAME`
  followed by finalclips.sh and newboard.sh. Baseline rendering used
  check-render.sh and compare.py baseline. Same-camera Cycles images
  at 18 selected times in frames 0–41 were held across the gaps and
  replayed at normal and half speed. Separate oblique frame 72 and
  closed raise frame 98 are in each after/ folder. Both 960-square H.264
  clips decoded via ffmpeg -v error -i FILE -f null -. The four .blend
  files each carry the entire walk, squat, raise clip.
- `.venv/bin/python "$D/validate.py" young senior maker mentor` verified
  the four task inputs, original references, motion, audit and worker
  digests, base body tracks and embedded atlas buffers. See report.json.
  All four have 121 audit samples, no reported intersections for either
  body labelling or globe/lid tests, zero doubled edges and no reported
  open, overused or collapsed body edges. Godot saw nine closed frames
  per clip. Khronos validation had zero errors or warnings. This excludes
  lid/skin and socket interior contact, subframes and untested region pairs.
  `.venv/bin/python -m pytest -q tests` gave 793 passes in tests.log.
  All four remain needs_review with visual approval pending.

## eye-source-04 · Blink closure and source skin detail

Local batch E is `.local/runs/eye-source-04`. D is eye-source-03 from
239974e. These are four regression subjects from D, without another 3D
generation run. None count as blind holdouts. The agent interfaces still
share the same fullbody operation. This run used the CLI on Mac.

- Ran `.venv/bin/python "$E/prep.py"` on fresh task copies. `openfigura
  preflight IMAGE` reports no errors for the four references in
  final/*-preflight.json. Silver-scarf lacks alpha. Maker and mentor have
  asymmetric silhouettes. Used the photo-paint path with the existing
  calibrated capture for maker via `D=$E bash "$D/portrait.sh" maker`.
  A connected dark area reaching the crop edge previously blocked
  portrait alignment. Retrying isolated darker contours enabled alignment
  (maker-portrait.json). Maker changes both portrait projection and lid
  treatment. The other three keep the same source GLBs.
- Discarded direct seam joins. Probes b6 and b7 showed collapsed edges or
  visible dark artifacts. The first fitted-skin run lost its surrounding
  patch before both lids were emitted (maker-first-failed.json). Retained
  the patch through both calls and added an integration test. The first
  stabilized version also pinned part of a long lash before closure.
  Replayed `bash "$E/test_gate.sh"` on both young scenes. The intermediate
  candidate in after/ reports a peak gap of 0.00901 of the lid span and
  is rejected by the new check. Final replay measures 5.43e-8 (gate.log).
- `bash "$E/final.sh"` ran fullbody --finish. `bash "$E/wait_render.sh"`
  ran GLB validation, Godot and Blender on the final results. All four
  have 121 samples, zero flagged intersections on the two body labellings
  and the four lid/globe pairs, zero doubled edges, nine closure samples
  and peak gap below 5.5e-8. No Khronos errors or warnings. Godot saw
  nine closed frames and a five-second, 19-bone clip. The completed export
  retains its own base atlas bytes and body animation data. Verified with
  `.venv/bin/python "$E/validate_final.py" young senior maker mentor`
  (report.json, validation.log). No socket interior or subframe guarantee.
- `bash "$E/continuous.sh"` filled missing frames for the earlier comparison.
  `.venv/bin/python "$E/compare_final.py" blink` and the same command with
  `transfer` produced final/{blink,transfer}.mp4. Each uses consecutive
  Blender frames 0–41 then a half-speed replay. Both decoded with FFmpeg
  and measured 960x960, 126 frames, 5.25 s. The PNGs with the same stems
  show source, prior, current. Frame 72 uses an oblique camera.
  Reopened final/after/young/motion.blend with Blender and
  `-P tools/body_first/blink_review.py -- "$E/replay-young"` (replay.log).
  All 44 replay RGB arrays matched the first render.
- `H=$D D=$E/final .venv/bin/python "$D/board.py"` measured image gradient
  p90 in fixed regions (final/*-diagnostics.json). Young frame 23 under-eye
  fell 1.50 to 1.12 while the wider ring rose 2.69 to 2.83. The upper arc
  is still visible. Senior frame 0 smile region rose 4.72 to 5.11. These
  are contrast changes only. Static creases remain weaker than the source,
  mentor's under-eye shading looks heavy and maker has a conspicuous
  temple boundary. Lids remain separate. All results need human review.
- `.venv/bin/python -m pytest tests -q` gave 801 passes (final/suite.log).
  Visual approval remains pending.

## eye-source-05 · Eye shading in studio and side lighting

Batch N is `.local/runs/eye-source-05`, E is eye-source-04 at fa89f08.
The delivered trial is `N/guarded/final`. The first trial in N/final
has stronger hard-light artifacts. Compare like-for-like at frame 23
(closure) and 72 (oblique). No character was manually edited.

- `bash "$N/pass.sh"` rendered separate albedo and uniform-material
  probes from E in N/inspect. Young retained a ring with uniform material,
  maker also had an albedo step. Independent geometry probes t3–t6
  exposed dark lash remnants or changed iris visibility. None shipped.
  Shading-only trials reused photo_paint and SciPy's thin-plate spline.
  See docs/engineering/upstream-reuse.md for pinned sources.
- `.venv/bin/python "$N/prep.py"` copied four existing task inputs and
  verified model artifacts. Preflight reports under final/*-preflight.json
  had zero errors. The senior reference lacks alpha and maker and mentor
  have asymmetric silhouettes. All are regressions, no new image-to-mesh
  runs. `bash "$N/final.sh"` ran fullbody --finish. The guarded repeat
  used N/guarded as the batch root with its own task copies. The CLI and
  MCP share the implementation. This batch exercised the CLI on Mac.
- `bash "$N/guarded/run_review.sh"` with N set to the guarded directory
  compared motion GLBs before reusing previously rendered frames for
  byte-identical controls. It reran Khronos and headless Godot on all four.
  `bash "$N/check-tool.sh"` replayed tools/body_first/blink_review.py
  --side-light on saved scenes. `bash "$N/guarded/assemble.sh"` combined
  matched consecutive Cycles frames 0–41, normal then half speed, and
  compared all GLB views to E. See guarded/assemble.log, guarded/review.log
  and guarded/final/after/*/{val.json,godot.log}.
- Guarded metrics from metrics.py measure the 95th percentile of local
  grayscale gradient in fixed crops, not aesthetic scores. Young upper
  lid at closure fell 7.109 to 5.596 under soft light. Side light rose
  7.632 to 8.756 (first attempt 11.402). Maker oblique temple fell
  4.256 to 2.550 and 6.801 to 6.103 respectively. Maker lower-lid side
  contrast increased 5.025 to 6.727. Side-lit shadows remain conspicuous.
  No welded topology, socket contact guarantee or visual approval.
- `.venv/bin/python -m pytest tests -q` gave 807 passes in
  guarded/final/suite.log. No baseline changes or collision relaxations.
- `.venv/bin/python "$N/finish.py"` saved report.json. Each guarded
  candidate passed 121 sampled poses, nine closure frames and both
  sets of body contact checks. Maximum normalized gap below 5.5e-8.
  Khronos reported zero errors and warnings. Godot reported nine closed
  frames per GLB. Senior and mentor stayed byte-identical to E. Changes to
  young and maker were confined to normals, eyelid RGB and morph normals.
  In eight matching relights the tool's largest per-image mean absolute
  RGB difference from the batch replay was below 0.001 on a 0–255 scale.
  No portrait re-projection or new weights were used.

## eye-source-06 · Socket depth and visible aperture

The comparison baseline is 9b48963. Batch N is
`.local/runs/eye-source-06`. Only `aperture/final` is the retained
candidate. All four inputs are regression subjects with existing model
artifacts. This batch did not run image-to-mesh generation, change
reference art or replace the golden baselines.

- `.venv/bin/python "$N/profile.py"` traced lid and scan depth in the
  eye frame (profile.log). The upper scan and lid on young intersect
  with opposing depth slopes. Joint smoothing alone (p2) rotated 12
  affected body triangle normals on young and 31 on maker past 90
  degrees. See `.venv/bin/python "$N/check.py" p2`. The integration
  now constrains signed area and edge growth on each layer.
- The first CLI trial (N/final) still obscured the eye. Running
  tools/body_first/eye_visibility.py on the two young GLBs measured
  open ratios of 0.895–0.936 (young-rejected.json). A sparse body
  corrective (morph/) restored the opening but made closed-lid contrast
  worse. This was discarded, including the extra weight track. Compare
  morph/final/metrics.json. Neither trial is an accepted model.
- `bash "$N/run_aperture.sh"` copied verified inputs into fresh tasks,
  ran CLI fullbody --finish, headless Blender, Khronos, Godot and a second
  lighting pass using blink_review.py --side-light. Preflight reported
  no errors, missing alpha on the senior source and asymmetry on maker
  and mentor. Commands and per-task logs are in N and aperture/.
  `bash "$N/visibility.sh"` compared two eyes, three camera yaws and
  four gaze angles on each of young and maker. Open and half-blink
  counts matched in all 48 pairs. No visible globe pixels in the
  sampled closed targets. See aperture/{young,maker}-visibility.json.
- In the same fixed image masks used for eye-source-05, young upper
  gradient p95 went from 5.596 to 4.472 in studio light and 8.756 to
  8.517 under a hard key. Maker lower changed from 4.732 to 3.500
  and 6.727 to 6.103 respectively. Young upper studio p99 increased
  from 26.567 to 30.034. These measure local contrast only. Hard side
  light still reveals an outline. The eye and face remain separate.
- `bash "$N/check_aperture.sh"` and `.venv/bin/python "$N/summarize.py"`
  verified the four CLI reports, artifacts, worker hashes and exposure
  records in report.json. All four had 121 samples, zero reported body
  and lid/globe intersection frames, zero doubled edges, nine closed
  frames in Godot and zero Khronos errors or warnings. Senior and mentor
  GLBs were byte-identical to baseline. Changed views on young and maker
  were limited to depth in body and lid positions and lid morph deltas.
  The per-target comparisons found zero reversed normals and maximum edge
  length ratios of 1.843 and 1.823 against the corresponding previous
  targets. No continuous collision claim. Human approval remains pending.
- `.venv/bin/python -m pytest tests -q` gave 815 passes in
  aperture/final/suite.log. See aperture/assemble.log for the 126-frame
  FFmpeg decode and probe of the 5.25 s studio comparison, 42 consecutive
  Blender frames at 24 fps followed by a half-speed replay.

## eye-source-07 · Matched reverse lighting

Batch N is `.local/runs/eye-source-07`. `bash "$N/run.sh"` used Blender
5.2.2 with blink_review.py --side-light --both-sides on the previously
verified eye-source-05/guarded and eye-source-06/aperture scenes for
young and maker. No model changes. `.venv/bin/python "$N/measure.py"`
checked the four saved scene hashes and 16 renders. The eight original
directions reproduced the previous RGB arrays exactly. See report.json
and reverse-23.png, reverse-72.png. The fixed-mask p95 gradient in
reverse lighting changed from 8.631 to 6.084 on young's closed upper
socket and 6.671 to 5.099 on maker's lower lid. Oblique temple p95
was 2.828 in both. The inner corner still has a hard edge. Visual
approval remains pending. Using --both-sides alone returned exit 2
without creating an output directory (negative.log).
`.venv/bin/python -m pytest tests -q` passed 815 tests (tests.log).

### 2026-12-31 · eye-source-08 · source-mode blink review

Manual local run from 37acf5f, recorded under `.local/runs/eye-source-08/`.
The user disabled scheduled sync. No automation or remote update in this run.
The fullbody finish worker now samples the post-pass scan and lids at
the inner corner, guards the measured opening from three directions,
and bounds the depth update. It also checks for joined lashes, narrow
stroke tips and eyebrow colour carried onto moving skin. Details and
limitations are in `docs/fullbody-preview.md`.

- `bash "$N/generate.sh" pilot` and `bash "$N/generate.sh" gardener`
  (N is the batch root) used the local Pixal runtime, 1024 resolution,
  4096 max tokens and a 2048 atlas. Runtime was 677.03 and 898.10 s.
  Inputs are two new synthetic adult portraits in full-body front view.
  Four older cases used verified task copies. No hand-edited animation.
- `openfigura fullbody "$N/source/$k" --artifact "$artifact" --finish`
  used model.glb for young, pilot and gardener, model-refined.glb for
  maker, senior and mentor. See final/*-result.json for the four older
  characters and final/{pilot,gardener}-clean.json for the two new ones.
  The two new *-result files are intermediate versions. Do not select
  them by timestamp. The matching final motion files are under final/after
  for the original four and final/cleaned for the new pair.
- The original release rejected pilot (eye contours) and gardener
  (proportions). See before/*/result.json. Portrait refinement on pilot
  separately rejected an ambiguous contour. Both comparison columns for
  the new cases share the corrected measurements. The left column runs
  the old finish code with only the required detection changes
  (before/*/core.json). The new characters informed the fixes. No blind
  quality claim. The other four comparisons use the prior GLBs.
- `python -m pytest tests -q` passed 824 tests (regression.log).
  All six candidates returned needs_review, 121 sampled poses, 11 body
  pairs, nine closure samples per model, no flagged body/eye collision
  frames, max measured lid gap ratio below 5.5e-8. These checks do not
  test every possible self intersection or guarantee a joined surface.
- `bash "$N/side.sh"` runs blink_review.py with --side-light --both-sides
  --blink-window on the two young review scenes. Frame 23 RGB matched
  the individual key renders exactly. On the 480 px tracked crops,
  p95 grayscale gradient magnitude in the fixed inner-corner region
  (22 < abs(x-240) < 45, 234 <= y < 295) fell in 30/32 frames across
  the two keys. At frame 23 it went from 6.519 to 5.590 and 7.018 to
  5.580. See window.json. This is a local contrast proxy, sensitive to
  skin detail and lash shape. In studio light senior went from 5.849
  to 6.021. Do not interpret all the cases as improvements.
- The rejected smoothing trial tex3 looked clean frontally but changed
  winding on 519 pilot triangles. wing6 also failed (122). The bounded
  candidate still shows a protrusion at the temple in profile. The
  pronounced grey patch on gardener's closed lid improved. Upper socket
  arcs, lower rim marks and scan quality remain open. No visual approval.
- `report.json` checks matching inputs, binding hashes and animation
  streams. Across the six exported comparisons, no changed triangles
  reversed orientation in the tested endpoints, no lash margin moved
  and no closed globe pixels appeared in the sampled visibility test.
  Pilot gained up to 0.75% open area at oblique angles. The other five
  had identical sampled counts. Pilot changed 19,375 atlas pixels
  including padding. Alpha stayed intact. See reproduce.log for the
  byte-identical final worker reruns on the first five models.
- Each final GLB had zero validator errors and warnings. Godot imported
  each 19-bone clip and detected nine blink frames. Review final/review.mp4
  (458 decoded frames at 24 fps), final/reference.png and the per-case
  Blender files. The four video sections show new roles, two keys on
  young, stylized regressions and narrow-eye regressions. Left is the
  comparison baseline. Replays hold frames without optical interpolation.

### 2026-12-31 · eye-source-09 · welded orbital Blender trial

Prior eye-source-08 pushed as caa0ce0 and verified with git ls-remote.
GitHub accepted the direct push with protected-branch bypass warnings.
This manual follow-up remains local. No scheduled sync.

- Prior inputs in N=.local/runs/eye-source-08, outputs in
  X=.local/runs/eye-source-09. Run `bash "$X/build.sh" review` with
  the repository environment (T=tools/body_first, N and X absolute).
  This calls `python tools/body_first/orbital_retopology.py` on source/pilot
  with final/pilot-clean.json and source/senior with final/senior-result.json.
  It verifies motion and base hashes and writes a fresh .blend per case.
  Existing directories are intentionally refused. See docs/fullbody-preview.md.
- The first cut selected the wrong internal layer by size. The retained
  cut uses the component nearest the measured eye. The initial planar
  triangulation made duplicate faces. The new phase-ordered bridge uses
  existing rim indices. BMesh welds local UV copies and creates body keys.
  Hidden walls required a separate cut. a14 had globe contacts and a15
  had wall self-crossings. Both remain diagnostic negatives only.
- `bash "$X/audit.sh" review` ran orbital_audit.py on each reloaded scene.
  See review/{pilot,senior}/orbital-audit.json and report.json. Shared
  cut edges L/R were 90/95 and 67/70. All 121 evaluated samples per
  character had zero flagged new patch or cavity intersections and zero
  flipped lid triangles. Nine closed frames per character had zero gap.
  Maximum lid edge ratios were 1.9761 and 1.4128 (rounded upward).
  Nearby scan-only BVH contacts remain, peaks 146/255 and 113/140.
  The count includes index splits. No global clean-mesh claim.
- blink_review.py rendered 44 studio poses and four side-light frames
  per case. Matched prior frontal renders from N, plus 16 fresh frames
  per version and character in the oblique view. See X/angle.py,
  compare.py and movie.py. FFmpeg decoded review/review.mp4, 218 frames
  at 24 fps. Review frame 23, frame 72 and the opposite key renders.
  Pilot's projecting wing is gone in the reviewed views. Eyelash taper,
  iris scale and the older character's reduced wrinkles need art review.
  Strong side light still reveals lower socket contrast. No GLB round trip.
- `.venv/bin/python -m pytest tests -q` passed 830 tests (X/regression.log).
  No new model, weights, vendor source or image generation. Reused existing
  SciPy csgraph and Blender BMesh and BVHTree. The local libigl snapshot
  documented in upstream-reuse.md expects connected indices and ICT's
  fixed correspondence is unavailable for these scans. No upstream edits.

## Eye source 10 — fixed globes, experimental local review

- Published the preceding trial as fb9df3e on main. Local evidence root
  Y is .local/runs/eye-source-10. Original scan and source-mode runs
  for young, senior, pilot and mentor come from eye-source-08. Two new
  original generated character inputs are Y/mechanic.png and Y/chef.png.
  See Y/input.sh, the two *-gen.json records and Y/source for local
  Pixal and fullbody runs. Chef initially failed with ambiguous brows
  and eyes. After a projected-row cross-check, reran
  `openfigura fullbody "$Y/source/chef" --finish` into Y/chef-retry.json.
  Original failure retained in chef.json.
- Rebuilt with tools/body_first/orbital_retopology.py, then reopened
  motion.blend with orbital_audit.py and blink_review.py in Blender
  5.2.2. See Y/{verified,verify-chef,do,frames}.sh and report.json.
  Use Y/revised/young and Y/final/{senior,mechanic,chef,pilot,mentor}.
  The earlier Y/final/young was superseded. Per-case hashes differ
  across preparation revisions. `.venv/bin/python "$Y/equivalence.py"`
  compared all final preparation arrays to the rendered inputs, see
  equivalence.log. Workers and strain solver hashes are in manifests.
- Each of six clips had 121 integer samples per eye, nine closed samples
  with zero measured gap, no flagged local nonadjacent intersections or
  lid flips, max normalized edge stretch 1.942 rounded up and relative
  radius drift below 0.000001. Opposite closed margins can fall in the
  neighboring eye's BVH. See Y/diag.py and per-frame opposite contact
  counts. These results cover the local clip only. Prior negatives
  include k/mechanic globe hits, m/young flips, g/gardener self hits.
  Gardener was not part of this final set.
- Y/publish.py media, combine and report assembled the rendered pairs.
  Y/final/all.mp4 concatenates pair, new and extra with FFmpeg. Decoded
  288 frames at 24 fps, including slow replays of frames 16–31. Baseline
  for senior and pilot is eye-source-09, others use pre-remesh fullbody
  renders. See compare-light-23.png and compare-reverse-23.png in each
  scene folder. Visible residuals include angular canthi, contrast below
  the lower lid, partial fine lines and dark temple marks in male cases.
  No visual approval or game round trip.
- `.venv/bin/python -m pytest tests -q` passed 834 (Y/regression-final.log).

## Eye surface study 01 — diagnostic, no asset promotion

At 3fcbf54, Z=.local/runs/eye-surface-study-01 and Y=.local/runs/eye-source-10
(absolute paths). Ran `bash "$Z/study.sh"` with Y and Z exported.
Blender 5.2.2 Cycles frames 0 and 23, identical side light, uniform gray
override with and without body custom normals. See Z/compare.png. Also ran
Z/neutral.py against eye-source-08/final/after/{young,senior}/motion.blend,
see geometry-0.png and geometry-23.png. The upper lid ridges on young
and lower orbital bulges on senior remain in the neutral renders.
`bash "$Z/trial.sh"` tested Blender Corrective Smooth on free lid rows
(length weighted, factor 0.5, 6 iterations). Z/report.json compares the
same five samples to the original audits. Young peak flip flags L/R 6/3,
up from 0/0. Senior 0/0. No full clip trial or visual approval. Original
scene hashes verified. No changes to the generator or published models.

## Eye surface 02 — constrained smoothing and registration study

W=.local/runs/eye-surface-02, Y=.local/runs/eye-source-10 and
Z=.local/runs/eye-surface-study-01, exported as absolute paths.
Source scenes were Y/revised/young and Y/final/{senior,mechanic,chef}.
No manual edits to faces. No source model rerun or overwrites.

- W/env is isolated CPython 3.12.13, see install.log and upstream-reuse.
  W/extract.sh sampled the two lids and neighboring scan. W/fit.py ran
  unanchored MeshMonk nonrigid fits of 675 ICT vertices per eye over 12
  iterations after initial scaling. W/registration.json shows lower mean
  nearest-vertex distances yet height ratios 1.221–1.445. The 42-point
  ICT face boundary and the moving lid are different anatomical loops.
  Do not use those ratios as a face identity score. Not adopted.
- W/probe_rig.py generated individual Rigify eye rigs from measured
  geometry. See W/data/*/rig-*.log and corresponding JSON. Sampled
  controls follow individual sphere constraints but paired endpoints
  missed at closure, particularly on the tall eyes. This was a separate
  control experiment. W/operators.log compares unconstrained libigl and
  robust operators. Both alone exceeded 2x stretch on young. v1 had
  lid-skin and lid-cap contacts, v4 stretch, v6 a small mechanic closure
  gap. W/review hit a vertex-order check before saving, fixed in final.
- Ran `bash "$W/go.sh" final young senior mechanic chef` with T set to
  tools/body_first and V to W/env/bin/python. The optional stand-alone
  orbital_surface.py uses robust-laplacian plus SciPy, existing strain
  relaxation, paired closure and local normal correction. All four
  scenes reloaded and audited 121 frames each. Zero flagged local
  intersections and flips. Gap zero at nine closed frames each.
  Max edge ratio 1.944 rounded up. Relative to incoming aperture, width
  fixed and height changed by less than 0.4%. This is not an image match.
- `bash "$W/render.sh"` and W/report.py (pair young senior, extra mechanic
  chef, report) produced W/final/all.mp4, decoded 192 frames at 24 fps.
  Window 16–31 plus slow replay, before on left. Compare gray-23.png
  and pair-light-23.png. Tall-eye ridges reduced, but lid relief also
  reduced, and cheek patches, asymmetric brows and lateral marks persist.
  Other cases show limited change. Visual approval pending.
- `.venv/bin/python -m pytest tests -q` 848 passed, W/tests.log.
  New stage is offline only. No game export, arbitrary rig or CLI/MCP claim.

## Eye surface 03 — reference-guided support band

D=.local/runs/eye-surface-03, W=.local/runs/eye-surface-02,
Y=.local/runs/eye-source-10, Z=.local/runs/eye-surface-study-01,
T=tools/body_first, V=W/env/bin/python (all absolute, Pillow added).
Inputs are the original Y connected scenes. W/final is the comparison
baseline. No external model generation. Changes are local and optional.

- D/a moved visible skin alone and crossed the senior interior. D/d
  shared motion across layers but introduced flips on young. D/j tested
  lash transfer, which also picked up the central pupil. Restricted it
  to the upper outer corner. D/final failed when indexing the pose axis
  as vertices. D/review failed to serialize span ratios. Keep both as
  negatives. The first regression run lacked a test import, corrected.
- Ran `bash "$D/final.sh" verified young senior mechanic chef` with
  --reference, see D/verified.log and D/verified/*/surface.json. Reopened
  all four Blender 5.2.2 outputs. Across 121 integer samples per eye no
  flagged local intersections, flips or gaps on the nine closed samples.
  Max edge ratio 1.969 rounded up. D/check.sh compared eye vertex hashes,
  unit scale and projected open margin positions in the two saved scenes.
  No differences. Depth of adjacent skin changed. These checks cannot
  certify the entire mesh, continuous motion, or visual identity.
- D/verified-render.sh, D/window.sh and D/report.py (pair young senior,
  extra mechanic chef, report), D/window.py produced verified/all.mp4
  and verified/sidelight.mp4. FFmpeg decoded 192 and 96 frames at 24 fps
  including slowed repeats of frames 16–31. Before left. See D/report.json.
- D/compare_source.py uses aligned source eye centers and the largest dark
  component within a fixed eye crop. At threshold 85 the two-eye mean
  overlap on young rose from 0.769 to 0.817. Senior changed from 0.556 to
  0.551, mechanic 0.402 to 0.402, chef 0.604 to 0.591. This heuristic
  includes iris, lighting and lashes, with sensitivity to threshold.
  See D/contour.json for 75, 85 and 95. Residuals include angular lash
  tips, faint cheek marks, asymmetric brow depth and a chef temple spot.
  No default promotion, game round trip or visual approval.
- `.venv/bin/python -m pytest tests -q` passed 853 in D/regression-final.log.
  Ruff checked tools/body_first/orbital*.py and tests/test_orbital*.py.

## Open eye review 01 — visual rejection

The user rejected the current appearance. Keep eye-surface-03 experimental.
I=.local/runs/open-eye-review-01. Ran I/report.py with the project Python.
October 5 Pixal and eye-source-08 young have identical input PNG hashes,
GLB binary buffers and scene JSON excluding asset metadata. Rendered
neutral frontal views using I/run.sh and I/blends.sh at frame zero with
Blender Cycles. Exclude before.png due to incorrect helper normalization.
I/reference.png shows the cropped source, Pixal, early separate eyelids
and the current candidate. I/stages.png also includes eye-surface-02.
The early movable version retains a more continuous lash at rest.
Current eye-region overlap scores are not a proxy for approval. No assets
were replaced and no solver settings were changed in this review.

## Rest lock 01 — separate body finishing from the eye experiment

Local batch U=.local/runs/rest-lock-01, registered in .local/catalog.json.
Used copies of eye-source-08/source/{young,senior} input, artifacts and
provenance. No generation rerun. The original for young matches the October
Pixal buffers per open-eye-review-01. The senior input is the previous
portrait-projected GLB. Source files and the old ledgers remain in place.

- Blender -b -P src/openfigura/backends/fullbody_audit.py -- "$U/binding"
  on the young base rig showed 3,441 doubled edges at peak, see binding/audit.json.
  Ran openfigura fullbody "$U/task" --finish --preserve-face (result.json)
  and repeated with --trim-support (trim-result.json). The first left a
  thin sole plate. A trial plane in U/trim.py left two collapsed and two
  overused edges and is rejected. Selecting a height between vertex levels
  gave 0.007785 of character height, 956,734 triangles and zero reported
  open, overused or collapsed edges. See feet.png and trim2/side.png.
- Ran openfigura refine-texture "$U/task" --tone guarded --views-dir
  ../tarotist-xiaoman/art/experiments/2026-10-05-pixal-local/xiaoman-pixal.svviews
  and openfigura fullbody "$U/task" --artifact model-refined.glb --finish
  --preserve-face --trim-support (guarded.json and guarded-result.json).
  Raw projection spilled bright skin onto dark lashes, see projected/face.png.
  Guarded is experimental and can still bake shadows or leave dark eye rims.
- Ran openfigura fullbody "$U/senior" --artifact model-refined.glb --finish
  --preserve-face (senior.json). All four finished runs need review. Each
  has 121 samples and 11 tested pairs with zero reported collision frames
  and zero doubled edges. No separate eyes, gaze or blink. Upper arms,
  mixed triangles and intra-region contacts are outside this test.
- U/verify.py checks GLB and audit hashes, embedded images and buffer views.
  report.json shows 1/29 views differs between the two trimmed motion files,
  the BaseColor. Mean absolute RGB difference from the static face in 8-bit
  units was 0.010 for body finish alone and 0.369 with trimming after
  reframing. Neither measures fidelity to the original artwork.
- Blender 5.2.2 Cycles via U/match.sh, U/render.sh and U/senior-close.py.
  Old motion scenes from eye-surface-03/verified. U/compare.sh stacks actual
  renders. compare.mp4 shows old, trimmed original colour, trimmed guarded.
  elder.mp4 shows old and preserved. Both decoded 120 frames at 24 fps.
  See face.png, elder.png and actions.png (frames 12/66/102). Senior skirt
  moves as one panel and arm creases remain. No cloth or blink acceptance.
- .venv/bin/python -m pytest tests -q passed 859 (tests.log). After minor
  test import/format cleanup, 70 focused tests passed (targeted.log).
  No default promotion or visual approval.

## Rest blink 01 — opt-in reversible expression on the existing surface

A=.local/runs/rest-blink-01, U=.local/runs/rest-lock-01. Reused the static
artifacts and copied input and provenance from U/task to A/cli, U/senior
to A/mcp, and eye-source-08/source/{pilot,gardener} to new tasks. No
generation, atlas editing, replacement globes or manual model edits.

- Ran openfigura fullbody "$A/cli" --artifact model-refined.glb --finish
  --preserve-face --trim-support --surface-blink (young.json). Ran
  .venv/bin/python "$A/invoke.py" for a real stdio MCP figura_fullbody
  call on silver-scarf with the same flags except trim_support
  (response.json, senior.json). Ran openfigura fullbody "$A/$k" --finish
  --preserve-face --surface-blink for pilot and gardener. Four needs_review.
- Initial A/blink.py compressed the mouth corners and reported 238 doubled
  triangle-edge entries in young (blink.log). V2 and v3 showed one
  nonadjacent triangle contact at closure in young (cross.json under
  v2/guarded and v3/guarded). The optional backend bounds local strain and
  adjusts displacements at BVH contacts. Precheck counts dropped from 1 to
  0 on young and 11 to 0 on gardener. The full Blender audit evaluated
  121 samples each, 11 body pairs, zero reported body collisions, doubled
  edges or nonadjacent intersections touching the morph. No continuous
  collision guarantee. Nine weight-one frames are not proof of lid closure.
- A/verify.py and A/extend.py verify output and audit hashes, including
  the GLBs used by the render scripts. Both familiar models retain the
  entire previous motion BIN as a byte prefix. Added a POSITION morph and
  its weight channel. Compared Cycles RGB at frames 0, 21, 23, 29 via
  A/control.sh and A/render.sh. Each of the 12 open-frame comparisons at
  0, 21 and 29 (two characters, two angles) was pixel-identical to the
  corresponding no-blink render. See report.json. This measures change
  from U, not resemblance to the original illustration.
- A/combine.sh, body.sh, extra.sh, additional.sh and ab.sh produced the
  comparison media. blink-24.mp4 and blink-6.mp4 repeat frames 19–32
  three times. actions.mp4 contains 120 continuous frames at 24 fps.
  Decoded videos with ffmpeg, counts in videos.log. Review same-frame.png,
  blink.png and additional.mp4. Pilot has dark lash blocks, gardener has
  visible sclera and distorted brows. Both fail visual inspection despite
  the geometry results. A tighter upper mask in brow/ made lash bleeding
  worse. Excluded. This is a painted blink without gaze or articulated lids.
- A/parts.py and section.py on the preserved senior mesh show separate leg
  components below 0.18 of normalized height and a common component with
  the hem below 0.205. A/side.py shows an existing notch in the silhouette.
  A/correct.py and dq.py ran on the reopened senior Blend. Corrective
  Smooth caused surface tears and Preserve Volume enlarged the knee bulge
  at frame 66. See hem/side.png and hem/compare.png. Neither adopted.
  The separate-body cloth worker cannot be applied directly to this mesh.
- .venv/bin/python -m pytest tests -q passed 863 in A/tests.log. Ruff
  checked surface_blink.py, blink_contact.py, character_finish.py,
  core/ops/fullbody.py and test_surface_blink.py. Local Mac only.
  Visual approval pending. No changes to the default eye path.

## Likeness review 01 — user rejected rest-blink-01

The user rejected the overall appearance. Previous geometry and playback
measurements remain historical evidence only. Exclude this batch from
quality baselines. C=.local/runs/likeness-review-01. Used A=rest-blink-01
under the same runs directory and E=../tarotist-xiaoman/art/experiments/2026-10-05-pixal-local.
No new generation or model edits. Ran bash "$C/review.sh", bash "$C/camera.sh",
bash "$C/lighting.sh" and bash "$C/fill.sh" in Blender 5.2.2 Cycles. Inputs
and board hashes in C/report.json. The final three use the original saved
954px input and camera. Compared frame zero at Blink weights 0 and 1 in
memory to isolate the expression from movement. No scene was saved.
Surface.png (lowercase surface.png on disk) shows the raised lash and
compressed eye region. In calibrated.png the original Pixal BaseColor
already lacks the reference iris gradient and clean pendant detail. The
guarded projection retains a dark irregular eye border. Rotating the lights
and changing the display transform in fill.png improves visibility of
the reflection but leaves the lash, pendant and collar defects. This is a
render comparison only. No preset was promoted.

## Charakuru offline review

Read public documentation and the source-available terms. No integration.
See docs/engineering/charakuru-offline-review.md for upstream pins and scope.
From the primary checkout, G=$PWD/.local/runs/charakuru-review-01 and
A=$PWD/.local/runs/rest-blink-01. After reviewing the two isolated modules,
ran the following local checks on four previously generated motion files.

    .venv/bin/python -I -B "$G/probe.py"
    node --permission --allow-fs-read="$PWD/../Local/Opensource/mazat/src/integration/vrm/expressions.mjs" --allow-fs-read="$G" --allow-fs-read="$A/final" "$G/expressions.mjs" > "$G/expression-check.json"

Both exited 0. report.json records GLB hashes and structure. The mocked
VRM mapping produced weights 0, 0.5, 1, 0, 0 on each tested Blink index.
This does not test eye construction, actual VRM playback, or appearance.
No Tripo or paid generation calls. No pre-existing assets were changed.

## Mazat native trial 01

C=.local/runs/mazat-local-01 under the main checkout, J=$C/runtime,
A=.local/runs/rest-blink-01, M=../Local/Opensource/mazat and
E=../tarotist-xiaoman/art/experiments/2026-10-05-pixal-local. Use absolute
paths when exporting those variables. Reused the sparse checkout at
9b1d42a93d1ac96f98878bb40704cdbf3b2e0862. No product worker changes.

- Copied LICENSE, README, src, tools, examples and package manifests
  into J. Used npm ci --ignore-scripts --no-audit --no-fund --omit=dev.
  Downloaded only library dependencies of the test recipes and QA, verified
  76 files against git ls-tree -r HEAD public/library. Large rig fetch
  timed out twice. C/range.py fetched and verified the same blob in ranges.
  Missing cap, zones, an invalid facePaint choice and initial missing write
  permission on exports were resolved locally. See retry logs and resources.json.
- Used bash C/exec.sh tools/create.mjs for momo, brown, bob and wave briefs
  (build.sh, retry.py). The local C/runtime/probe.mjs calls skirtPoses(true)
  and scoreSkirt on both exported dresses. Each had four warning samples
  out of 477, including crouch, sit and both high knees. Native walk 0/42.
  C/runtime/measure.mjs reads sparse morph streams per face primitive.
- In C ran node web.mjs momo brown, node more.mjs bob wave and node
  web.mjs previous. MOVIE=1 node web.mjs brown used native idle and walk.
  The renderer serves local files via intercepted requests and blocks other
  origins. Native VRM materials use MazatPlugin. Previous GLB uses its PBR
  materials under the same lights and orthographic framing scaled by height.
- retarget.py reads the prior 121-sample GLB timeline. node mapped-web.mjs
  brown previous and node more-mapped.mjs wave drove the normalized rig.
  J/testclip.mjs replayed the mapped rotations through scoreSkirt. Frames
  58–76 warn on the dress, including 20.5% flipped and 27.1% crushed at
  frame 66. Original motion was not softened to pass. The test excludes
  live spring dynamics and is not full-body collision certification.
- export.py and wave-export.py baked recorded local joint tracks plus the
  source blink timeline into GLB copies. Early Blender check used a rear
  camera and generic material defaults. Use review/run.sh and cardigan/run.sh
  for final front views, backface handling, packed Blend reopen, finite
  evaluated vertices and animation tests. Blender 5.2.2, 0–120. Native
  MToon and VRM runtime metadata are not preserved by the Blend conversion.
- ffmpeg boards.sh, compare.sh and align.sh produced comparisons.
  Python verify.py returned 0, verifying input digests, four VRMs, both
  Blender playback logs and five decoded video counts. See report.json,
  aligned.png, eyes.png, crouch.png, comparison.mp4 and brown.mp4. The
  parameter trials do not reproduce the source design. No promotion.
