# OpenFigura product brief

## One sentence

A local, free, inspectable **Image-to-3D and asset-production workbench** —
for game assets, 3D printing, and AI agent pipelines — running entirely on
your own machine without cloud uploads or per-credit billing.

## Dual-surface positioning: one engine, three thin frontends

OpenFigura is **both** an agent-callable tool layer and a direct human
modeling workbench over one deterministic core (`openfigura-core`):

1. **MCP Server (`openfigura-mcp`)** — for AI agents (Codex, opencode,
   Claude Code) automating multi-step 3D production and regression checks.
2. **CLI (`openfigura`)** — for shell scripts, batch sweeps, and CI.
3. **Local Web Studio (`openfigura-ui`)** — for human creators who want
   traditional, point-and-click Image-to-3D generation, offline 3D viewport
   inspection, candidate comparison, Game/3D-Print processing, and explicit
   visual approval *without needing an agent in the loop*.

Every frontend calls the exact same `core/engine.py` verbs and writes to the
same append-only `provenance.json` ledger. A task started in the Web Studio
can be inspected or exported by an agent, and an agent-generated batch can be
reviewed and approved visually in the Web Studio.

## Target asset verticals

- **High-quality Image-to-3D**: pluggable local open-source generators
  (`pixal3d.cpp` today; multi-backend comparison via TripoSG / Hi3DGen /
  Hunyuan3D next), with preflight quality gates and candidate comparison.
- **Game-ready 3D assets**: use-case polycount budgets (`game` 20k,
  `animation` 50k, `vr_ar` 20k), decimation/retopology, UV unwrap, high-to-low
  normal/AO baking, ground/center pivot alignment, FBX engine presets
  (Godot/Blender/Unity/Unreal), and experimental neural rigging/motion.
- **3D Printing**: deterministic local `print-check` (watertight/open edges,
  non-manifold detection, connected shells, overhang area, bed contact,
  `unit_scale_mm` scaling, build-volume fit, optional wall-thickness proxy)
  and STL/OBJ delivery.

## Why this exists

Commercial image-to-3D platforms look like magic but are mostly three
commodities in a trench coat:

1. Open generation models (TRELLIS-family, Hunyuan, Tripo's own OSS
   ancestors) running on rented GPUs,
2. A thin pipeline of matting, framing, cleanup, retopology and rigging,
3. A polished web UI with per-credit billing.

The models are already public. What no one has published is the boring
middle: a stable, reproducible, agent-callable toolchain that turns "here
is a character sheet" into "here is a verified, textured, provenance-
documented asset" *on your own machine, without uploading your unreleased
game art to a third party*.

That middle layer is this project. It is deliberately **not** an agent —
Codex, opencode and Claude Code already exist and are better at
orchestration than anything we could add. OpenFigura is the tool surface
they call: MCP server + CLI over one engine, with a provenance ledger that
makes every claim re-runnable.

## Who it's for

- Indie game developers and 3D-printing makers who want a local workbench
  that never uploads unreleased art to a vendor's servers.
- Creators who want traditional visual Image-to-3D controls (upload, seed,
  3D preview, optimize, print-check, approve, export) without mandatory AI
  chat orchestration.
- Agent users who want `figura_generate` and `figura_*` tools to just work,
  honestly.
- Teams that need asset reproducibility: same input + same seed + recorded
  command = same GLB, months later, in CI.

## Success criteria (falsifiable)

- v0.2: a Pixal3D-generated character passes retopo → rig → skin-check →
  idle/walk, verified in a real Godot frame, with the entire chain recorded
  in one provenance ledger. Tripo charges credits for each of those steps.
- Adoption honesty: we will not claim parity with commercial polish where
  we have none (face/finger topology still needs human work in v0.2 —
  that's stated, not hidden).

## Speed stance

We do not compete on wall-clock speed, and we will not pretend to. The
measured 27-minute generation on an M5/16GB laptop is the floor of our
range, not the ceiling: run time belongs to the operator's hardware, and
the same open models are minutes — not tens of minutes — on CUDA
backends. No speed figure enters this project's prose before our own
ledger measured it; a backend x VRAM-tier x seed benchmark matrix is
tracked as loop task L14 and its numbers ship with their provenance.

What we promise instead of fast: nothing wasted. Verified stages are
reused by hash (identical inputs never re-run), interrupted work resumes
from the ledger, and the same input plus seed reproduces identical bytes
months later. A cloud service is fast only while you keep renting it; a
local run gets faster once, on hardware you already own, and every
iteration afterwards costs nothing but time you chose to spend.

Deliberately not cloud-fast: speed belongs to your hardware, waste
belongs to nobody, and every claim carries its ledger.

## Business-model stance

OpenFigura will not offer a hosted service, will not add telemetry, and
will not accept a contribution that breaks any of those. AGPL is chosen so
that if a vendor *does* wrap it as a service, they publish their server
code. Our moat is the schema (provenance format, backend conformance), not
secrecy — there is nothing secret here, by design.
