# OpenFigura product brief

OpenFigura supplies local 3D operations to existing agents, DCC integrations
and automation scripts. The caller chooses the model provider, decides which
operations to run and presents the results to a human. An artist can also
use the CLI directly and inspect candidates in Blender or a game engine.

## Interfaces

- The CLI prints machine-readable results for scripts, CI and shell agents.
- The local stdio MCP server exposes the same operations and input schemas.
- The [OpenFigura Skill](../skills/openfigura/SKILL.md) teaches the client
  how to order operations, interpret diagnostics and preserve human review.

One engine owns task state, backend adapters and validation. Existing task
folders survive the retirement of the Web Studio. Use a fresh name for new
work and pass the existing root to inspect, render or review a prior task.
There is no bundled IDE, model provider, chat loop or hosted service.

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

## Acceptance

A generator can produce a dense textured mesh that still fails a motion
test. Keep the source immutable. Compare the original and bound rest views,
inspect sampled movement, report geometry failures and re-import into the
target runtime. A human decides whether appearance meets the brief.
The [full-body study](fullbody-preview.md) shows the current limits.

## Runtime and cost

Generation time depends on the model, hardware and input. Two locally
measured Metal runs at the same settings took 812 and 3,026 seconds.
Plan for timeouts and inspect the ledger before retrying. Reuse a verified
cache hit only when the operation supports it. Reproducibility is tested
per operation and environment.

OpenFigura has no provider account or telemetry. External agents decide
which files and tool results enter their model context. Backend code,
weights and source art each have their own terms.
