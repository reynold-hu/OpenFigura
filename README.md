<p align="center">
  <img src="assets/logo-wordmark.png" alt="OpenFigura" width="520"/>
</p>

<p align="center">
  <strong>Local, private, auditable Image-to-3D &amp; 3D asset workbench</strong><br/>
  For <strong>AI Agents (MCP)</strong>, <strong>Traditional Visual Modeling (Local Web Studio)</strong>, and <strong>Scripts / CI (CLI)</strong> — zero cloud uploads, zero credits.
</p>

---

**OpenFigura** turns a single reference image into an inspected, multi-view rendered, provenance-documented 3D asset **entirely on your own machine** — built for **game development**, **3D printing**, and **reproducible agent pipelines**.

- **Direct human UI — no agent required:** launch `openfigura-ui` for a 100% offline, zero-CDN local Web Studio with drag-and-drop Image-to-3D generation, an interactive WebGL2 GLB viewport, 4-view gallery, candidate comparison, Game/3D-Print tools, and human visual review.
- **Agent-native tool surface:** register `openfigura-mcp` in Codex, opencode, or Claude Code to expose 39 self-describing `figura_*` MCP tools (1:1 mirrored with the `openfigura` CLI).
- **CPU-first core, pluggable open-source backends:** preflight, GLB inspection, printability checks, scorecard, Blender mesh/bake/render, Instant Meshes quad retopo, gltfpack runtime optimization, and Manifold watertight/split-to-print all run on CPU. GPU generators (`pixal3d`, `triposg`, `hi3dgen`) and neural rigging/motion (`mia`, `unimate`) are optional env-discovered accelerators reported honestly as `unavailable` when absent.

> **New to OpenFigura?**
> - Full CLI &amp; MCP manual: [`docs/usage.md`](docs/usage.md)
> - Reference-image prompt guide: [`docs/input-guide.md`](docs/input-guide.md)
> - Open-source ecosystem &amp; backend roadmap: [`docs/opensource-ecosystem-roadmap.md`](docs/opensource-ecosystem-roadmap.md)

---

## Real Local Output Showcase (Input → Neutral 3D Renders)

Every render below was produced locally on a single RTX 4060 via OpenFigura's `pixal3d` backend (`res 1024`, `atlas 2048`) and evaluated under **neutral orthographic Blender studio lighting** — never beautified generator previews.

### 1. Armored Character (`dark-knight`) — Single Image → 970k-Tri Textured 3D

![Dark Knight reference input to neutral 3D multi-view renders](assets/showcase-dark-knight.jpg)

*Source: `golden/cases/dark-knight/input.png` · Backend: `pixal3d` (`seed 42`, `res 1024`, `atlas 2048`) · **970,044 triangles** · 158.4 s · `inspect ok` · sha `94548b19…` · `visual_approval: pending`.*

### 2. Sculpted Bust (`head-sculpt-seed44`) — Human-Approved &amp; Published Delivery

![Head sculpt reference input to approved seed-44 neutral 3D renders](assets/showcase-head-sculpt.jpg)

*Source: `golden/cases/head-sculpt/input.png` · Backend: `pixal3d` (`seed 44`, `res 1024`, `atlas 2048`) · **990,366 triangles** · 302.0 s · `inspect ok` · sha `bda09c0b…` · **`visual_approval: approved`** (reviewer: Reynold Hu, published `export-manifest.json`).*

### 3. Stylized Character &amp; Hard-Surface Prop (`xiaoman-front` &amp; `tarot-box`)

![Stylized character and tarot box reference inputs to neutral 3D front renders](assets/showcase-stylized-and-prop.jpg)

*Left (`xiaoman-front`): `pixal3d` (`seed 42`), **955,004 triangles**, 154.9 s, sha `f322b90d…` (also rigged with MIA 52-joint Mixamo skeleton &amp; driven in UniMate motion gates). Right (`tarot-box`): `pixal3d` (`seed 42`), **960,878 triangles**, 386.3 s, sha `62ac6f57…`. Both `inspect ok`, `visual_approval: pending`.*

### 4. Local Web Studio (`openfigura-ui`) — Traditional Modeling UI, 100% Offline

![OpenFigura Local Web Studio with live 990k-tri GLB in offline WebGL2 viewport](assets/showcase-studio-ui.jpg)

*Live screenshot of `openfigura-ui` (`127.0.0.1`, zero external CDN) rendering the 44.9 MB / 990,366-triangle `head-sculpt-seed44` GLB directly in the built-in offline WebGL2 viewport, showing the human approval badge, task workspace browser, and non-agent Generate / Game-Mesh / 3D-Print / Review-Export panels.*

---

## Architecture: One Engine, Three Thin Frontends

```
                     reference image + parameters
                                  │
       ┌──────────────────────────┼──────────────────────────┐
       ▼                          ▼                          ▼
 Local Web Studio            MCP Server                     CLI
  (openfigura-ui)         (openfigura-mcp)              (openfigura)
  offline WebGL2 UI      Codex / opencode /           scripts, batches,
  for human creators        Claude Code                    & CI
       └──────────────────────────┼──────────────────────────┘
                                  │  identical verbs (39 CLI ↔ 39 MCP)
                                  ▼
                ┌───────────────────────────────────┐
                │   openfigura-core (core/ops/*)    │
                │  task workspace · provenance.json │
                │  SQLite v2 cache · stdlib GLB I/O │
                └─────────────────┬─────────────────┘
                                  │  env-discovered backends (21 registered)
       ┌──────────────────────────┼──────────────────────────┐
       ▼                          ▼                          ▼
  Image-to-3D                Game Pipeline              3D Printing
  pixal3d (Metal/CUDA)   Blender mesh/bake/render     print-check (stdlib)
  triposg (MIT, CUDA)    Instant Meshes (BSD-3)       Manifold watertight &
  hi3dgen (MIT, CUDA)    gltfpack (MIT, guarded)      planar split (Apache-2)
                         FBX presets · MIA · UniMate  STL / OBJ / 3MF path
```

Every verb appends its exact command, exit code, wall time, and input/output SHA-256 hashes to `provenance.json`. A task created in the Local Web Studio can be inspected or exported by an agent, and an agent-generated candidate sweep can be rotated, compared, and approved by a human in the Web Studio.

---

## Capabilities by Vertical

| Vertical | Verbs (CLI / MCP) | Backends &amp; Guarantees |
|---|---|---|
| **Image-to-3D** | `new`, `preflight`, `generate` (`--dry-run`), `compare` | `pixal3d`, `triposg` (MIT), `hi3dgen` (MIT normal-bridging); input symmetry/resolution/alpha/face preflight; multi-seed side-by-side compare + atlas stats |
| **Game Assets** | `mesh`, `bake`, `pivot`, `pack`, `export` (`--fbx-preset`), `rig`, `autorig`, `transfer-rig`, `skin-check`, `skin-probe`, `retarget`, `animate` | Blender CPU decimate/UV/bake/render, **Instant Meshes** (BSD-3) quad retopo, **gltfpack** (MIT) packing with topology-regression guard, use-case polycount budgets (`game` 20k, `animation` 50k, `vr_ar` 20k), Godot/Blender/Unity/Unreal FBX presets, MIA autorig &amp; NC-gated UniMate motion |
| **3D Printing** | `print-check`, `print-prep`, `score --profile print`, `export --format stl` | Pure-stdlib welded-topology checker (open/non-manifold edges, shells, overhang, bed contact, `unit_scale_mm`, build-volume fit, optional PyMeshLab wall-thickness proxy) + **Manifold** (`manifold3d`, Apache-2.0) watertight cleanup &amp; planar split-to-print |
| **QA &amp; Delivery** | `render`, `inspect`, `score`, `evaluate`, `review`, `publish`, `workflow-*`, `execute` | Neutral Blender Cycles 4-view renders, Khronos `glTF-Validator` + `trimesh` optional validators, mandatory human `review` before immutable `publish`, domain-isolated SQLite v2 stage cache |

---

## Quick Start

### 1. Install

```sh
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"          # core + CLI + MCP + pytest
openfigura backends              # honest probe of every registered backend
```

### 2. Option A — Traditional Visual Workbench (No Agent Required)

```sh
openfigura-ui --tasks-dir tasks --port 7860 --open
# or: python -m openfigura.web --tasks-dir tasks --port 7860 --open
```

Drop a reference image into the left panel, preview `Dry-Run`, click **Generate**, inspect the 3D GLB in the offline WebGL2 viewport, run `Print Check` or `Game` optimization, record your explicit human `Approve`, and export to GLB / FBX / STL / OBJ / USD.

### 3. Option B — CLI Pipeline (Scripts &amp; CI)

```sh
# 1) Create a task workspace and stage your reference image
openfigura new reference.png -o tasks --name hero-01

# 2) Dry-run plan preview (writes nothing, 0 credits) then generate locally
openfigura generate tasks/hero-01 --backend pixal3d --seed 42 --dry-run
openfigura generate tasks/hero-01 --backend pixal3d --seed 42

# 3) Inspect structure, render neutral multi-views, and check printability
openfigura inspect     tasks/hero-01
openfigura render      tasks/hero-01 --facing 180
openfigura print-check tasks/hero-01 --params '{"build_volume_mm":[220,220,250],"unit_scale_mm":100}'
openfigura evaluate    tasks/hero-01

# 4) Game optimization or 3D-print split (optional external backends)
openfigura mesh       tasks/hero-01 --operation retopo --backend instant-meshes --use-case game
openfigura pack       tasks/hero-01 --params '{"meshopt":false,"quantize":false}'
openfigura print-prep tasks/hero-01 --operation split --params '{"axis":"auto"}'

# 5) Human visual review and engine/slicer delivery
openfigura review  tasks/hero-01 --verdict approved --reviewer "Your Name" --note "Clean front and 3/4"
openfigura export  tasks/hero-01 --format fbx --fbx-preset godot --dest delivery/hero-godot
openfigura publish tasks/hero-01 --dest delivery/hero-published
```

### 4. Option C — MCP Server for AI Agents

Register `openfigura-mcp` in your MCP client (e.g. `opencode.json`, Codex, or Claude Code):

```json
{
  "mcp": {
    "openfigura": {
      "type": "local",
      "command": [".venv/bin/openfigura-mcp"],
      "enabled": true
    }
  }
}
```

All 39 `figura_*` tools mirror the CLI verbatim and carry maturity tags (`[core]`, `[experimental]`, `[nc-gated]`).

---

## vs. Cloud 3D Platforms

Category-level architectural differences (from public documentation as of 2026-10):

| | OpenFigura | Tripo AI | Meshy AI | Hi3D |
|---|---|---|---|---|
| Where generation runs | **Your machine** | Cloud | Cloud | Cloud |
| Unreleased art leaves your PC | **Never** | Yes (upload) | Yes (upload) | Yes (upload) |
| Pricing | **Free (AGPL)** | Credits / subscription | Credits / subscription | Credits / subscription |
| Interfaces | **Local Web Studio + MCP (39 tools) + CLI** | Web / API | Web / API / MCP | Web / Desktop / MCP |
| Reproducibility | Seed + `provenance.json` → byte-identical on same host | Opaque server pipeline | Opaque | Opaque |
| Audit &amp; approval | Append-only SHA-256 ledger + human-only `review`/`publish` | Platform history | Platform history | Platform history |
| Topology / print / rigging | Explicit inspectable stages (`mesh`, `pack`, `print-prep`, `autorig`) | Automated, opaque | Automated, opaque | Automated, opaque |

**What we do not claim:** we do not claim parity with commercial polish where we have none. Raw image-to-3D outputs are dense ~1M-triangle meshes whose faces, hands, and seed-to-seed texture variance depend on the input and backend; visual approval always belongs to a human inspecting neutral renders.

*Tripo, Meshy, and Hi3D are trademarks of their respective owners. OpenFigura is an independent open-source project and is not affiliated with or endorsed by any of them.*

---

## Honest Limits &amp; Testing

- **Zero-dependency test suite:** `python -m pytest tests -q` runs **699 tests** (including the v0.3 Backend Conformance Suite and Local Web Studio end-to-end tests) on a bare machine with nothing installed except Python + dev extras.
- **External runtimes stay external:** heavy binaries and model weights are never committed to git. Missing runtimes (`pixal3d`, `triposg`, `hi3dgen`, `instant-meshes`, `gltfpack`, `manifold`, `mia`, `unimate`) are probed honestly via env vars and reported as `unavailable` with exact setup instructions.
- **Evidence policy:** verified runs and timings live in [`docs/PROGRESS.md`](docs/PROGRESS.md); plans live in [`ROADMAP.md`](ROADMAP.md).

## License

**AGPL-3.0-only** — code only. **3D assets you generate are yours** (output exemption, Blender-style). External backends and model weights keep their own licenses, recorded verbatim in every task's `provenance.json`. See [`LICENSES.md`](LICENSES.md) and [`TRADEMARK.md`](TRADEMARK.md).
