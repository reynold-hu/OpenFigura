<p align="center">
  <img src="assets/logo-wordmark.png" alt="OpenFigura" width="440">
</p>

<h1 align="center">Local 3D tools for your agent</h1>
<p align="center">
  <a href="docs/README.zh-CN.md">中文说明</a> ·
  <a href="#try-it-without-a-gpu">Quick start</a> ·
  <a href="docs/agent-integration.md">Connect your agent</a> ·
  <a href="skills/openfigura/SKILL.md">Skill</a> ·
  <a href="docs/fullbody-preview.md">Motion tests</a>
</p>

Give your existing agent a reference image. Ask it to generate a textured mesh,
render it in Blender, try a walk cycle and bring back the frames where it breaks.
OpenFigura provides **46 tools over local MCP and CLI**, a portable Skill and
a task folder that another agent can pick up.

The host handles conversation and model choice. OpenFigura runs the operations
on your machine. No bundled IDE, chat model, provider key or OpenCode install
is required. The CLI also works directly from scripts and CI.

### What happens when the hand lifts the armor?

![Blender animation comparing the old binding on the left with the revised one on the right](assets/motion/armor.gif)

**Left** · The hand pulls the hip plate up with it. **Right** · The revised
solver follows the mesh from elbow to hand, then gives the arm room to swing.
At [frame 102](assets/motion/hand-clearance.png), both versions report zero
tested collisions. The old mesh still has 21,802 edges stretched past double
length. The new one has zero in that frame. **The full clip still fails**
because the hip plates deform during the squat.

## Try it without a GPU

Use Python 3.10 or later. Start in the parent directory of your checkout.

```sh
git clone https://github.com/reynold-hu/OpenFigura.git
cd OpenFigura
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[mcp,fullbody]"
python examples/agent_preview.py golden/cases/xiaoman-front/input.png
```

On Windows PowerShell, use `py -3.12 -m venv .venv` and
`.\.venv\Scripts\Activate.ps1` for the two environment steps.

The [sample client](examples/agent_preview.py) starts the MCP server, lists
tools, checks the image, copies it into a new task and requests a dry run.
Look for `plan.executed: false`. Read the matte warning and `plan.blockers`.
A missing generator is expected on a fresh machine. This example writes
a task and its input ledger, and runs no inference.

For a dependency-free CLI path, install with `python -m pip install -e .`
and try `openfigura preflight golden/cases/xiaoman-front/input.png`.

## Connect your agent

Use the absolute path to the installed `openfigura-mcp` executable. For
example, from the checkout on macOS or Linux, choose your client:

```sh
codex mcp add openfigura -- "$PWD/.venv/bin/openfigura-mcp"
```

```sh
claude mcp add openfigura -- "$PWD/.venv/bin/openfigura-mcp"
```

For OpenCode, Windows, any other stdio MCP host or a shell-only agent,
see [client configurations and example calls](docs/agent-integration.md).
Load [the Skill](skills/openfigura/SKILL.md) into the client to teach it the
workflow. The Skill is optional and runs no server by itself.

**First request to paste into your agent**

> Use OpenFigura to preflight this image. Show any warnings, check which local
> backends are installed, and create a fresh task. Dry-run Pixal3D with seed 42.
> Return the task root, blockers and planned outputs. Stop before inference.

**For a task that already contains a standing Pixal character**

> Keep the original GLB. Run the fullbody preview with the humanoid profile.
> Report the worst stretch frame, any intersecting regions and the diagnostic
> folder. Show the rest pose and motion frames if rendered. Leave approval pending.

The former Local Web Studio and its HTTP API have been retired. Existing
task folders remain usable. [Migrating from Studio](docs/agent-integration.md#existing-studio-tasks).

## From an image to a motion test

Install the [backend runtime and weights](docs/usage.md#2-register-backends-environment-not-code)
separately. Blender must be on PATH for the full-body audit. In the commands
below, replace `ref.png` with one front view and use a fresh task name.

```sh
openfigura backends
openfigura preflight ref.png
openfigura new ref.png -o tasks --name hero-01
openfigura generate tasks/hero-01 --backend pixal3d --seed 42 --dry-run
```

Resolve input errors, inspect warnings and check `would_proceed` before
running the expensive step. Check each result before continuing.

```sh
openfigura generate tasks/hero-01 --backend pixal3d --seed 42
openfigura inspect tasks/hero-01
openfigura render tasks/hero-01 --facing 180
openfigura fullbody tasks/hero-01 --profile humanoid
```

For human scans with visible eyes the optional [character finishing pass](docs/fullbody-preview.md#optional-character-finishing)
adjusts skin weights and checks collisions. Articulated eyes and lid morphs
require a matching original image in the task ledger. Standalone GLBs retain
their existing eyes. Install `.[character]` and pass `--finish` or set `finish=true` on
`figura_fullbody`. Compare the open eyes with the original image and inspect a full blink.

Use `--profile armor` for a standing armored biped. The experimental
preview creates a **separate** motion GLB with 19 joints. Its
`directory` field points to the task-relative audit, profile and Blender log.
The render command above shows the static model. Follow the
[Blender preview recipe](docs/fullbody-preview.md) to render the animation.
A successful tool call can still return `rejected`.

## Local results

### Two original mechanical designs

![Original design, static Pixal mesh, walk, squat and arm raise for two robots](assets/motion/armor.png)

Original reference designs generated with ImageGen. Pixal3D on Apple Metal,
seed 42, resolution 1024, atlas 2048. The light and heavy models took 812 s
and 3,026 s respectively. Both lost fine surface wear and visor brightness.
The Blender renders show the generated surfaces.

### Two human characters

![Original mesh, bound rest pose, walk, squat and raised arm for Xiaoman and Silver Scarf](assets/motion/characters.png)

The same solver ran on four static meshes. The first two columns above
compare the original and bound rest views. All four GLBs were re-imported
in Godot. Each clip contains 120 frames at 24 fps.

| Character | Frames with tested intersections | Peak edges over 2× rest length | Decision |
|---|---:|---:|---|
| Xiaoman | 0 | 3,441 | Rejected · stretch, joined soles |
| Silver Scarf | 15 | 3,664 | Rejected · coat contacts and stretch |
| Light armor | 0 | 0 | Needs visual review |
| Heavy armor | 0 | 3,469 | Rejected · squat deformation |

The check samples 11 region pairs. It misses upper arms, mixed-region
triangles, within-region contacts and motion between samples. A rigid plate
can also bend without crossing either threshold. See [the measurement
limits](docs/fullbody-preview.md) and [run evidence](docs/PROGRESS.md).

<details>
<summary>More reference-to-render examples · RTX 4060</summary>

#### Armored character · 970,044 triangles

![Armored character and four Blender views](assets/showcase-dark-knight.jpg)

#### Head sculpt · 990,366 triangles

![Head sculpt reference and multiple rendered angles](assets/showcase-head-sculpt.jpg)

#### Stylized character and prop

![Character and tarot box with neutral renders](assets/showcase-stylized-and-prop.jpg)

</details>

## Material evidence

Use [avatar-audit](docs/avatar-audit.md) to measure blink displacement by material, inspect Mazat skirt folding and test a separate corrective clip.

Use [material-probe](docs/material-probe.md) to read GLB shader values
and optionally compare local DMS46 predictions on two Blender views.
Image labels inform inspection. Physics stays unassigned.

## Choose an operation

| Goal | CLI commands | What to check |
|---|---|---|
| Generate and compare | `preflight`, `generate`, `compare`, `render` | Alpha, facing, silhouette and seed |
| Protect appearance | `refine-texture`, `design-lock`, `material-plan` | Front-view drift, texture lineage, shader values |
| Prepare a game mesh | `mesh`, `bake`, `pivot`, `pack` | Topology, UVs and target budget |
| Bind and animate | `autorig`, `transfer-rig`, `retarget`, `animate`, `fullbody` | Rig fit, deformation and backend terms |
| Diagnose and repair | `skin-check`, `skin-probe`, `skin-repair`, `cloth-repair` | Reported failures and actual moving surfaces |
| Prepare a print | `print-check`, `print-prep` | Open edges, scale and build volume |
| Deliver | `inspect`, `evaluate`, `review`, `export`, `publish` | Hashes, review and format losses |

Use `openfigura --help` or MCP `tools/list` for the installed tool set.
Plan retries from the task's `provenance.json`. Assign distinct task roots
to concurrent writers. Only a human can grant visual approval.

## Project

[Manual](docs/usage.md) · [Input quality](docs/input-quality.md) ·
[Backend licensing](LICENSES.md) · [Roadmap](ROADMAP.md) ·
[Contributing](CONTRIBUTING.md) · [Trademark policy](TRADEMARK.md)

OpenFigura code is licensed under [AGPL-3.0-only](LICENSE). External tools,
weights, reference art and generated outputs have separate terms. Processing
is local. Your agent client controls what it sends to its model provider.
