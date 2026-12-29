# Connect an agent to OpenFigura

OpenFigura accepts local paths and runs tools with the permissions of the
process that launches it. Use a trusted checkout and a workspace dedicated
to your assets. An agent on a different machine needs access to the same
files. Keep provider keys in your host, outside the repository.

## Choose the interface

| Client capability | Integration |
|---|---|
| Local MCP over stdio | Launch `openfigura-mcp` and discover operations with `tools/list` |
| Shell or subprocess tools | Call `openfigura` with an argument array and parse stdout as JSON |
| Skills or project instructions | Load [SKILL.md](../skills/openfigura/SKILL.md) alongside either interface |
| Python orchestration | Start with the [runnable MCP example](../examples/agent_preview.py) |

Install from the [repository root](../README.md#try-it-without-a-gpu).
Use absolute executable and asset paths. If the client launches outside
your terminal, set `OPENFIGURA_PIXAL_RUNTIME`, `OPENFIGURA_PIXAL_MODELS`
and the PATH containing Blender in the **server's** environment. The
backend probe runs there. Reconnect the client after changes.

## Client examples

### Codex

Run `codex mcp add openfigura -- "$PWD/.venv/bin/openfigura-mcp"` from the
checkout on macOS or Linux. Alternatively, merge the following entry into
`~/.codex/config.toml` and substitute your real path.

```toml
[mcp_servers.openfigura]
command = "/absolute/path/OpenFigura/.venv/bin/openfigura-mcp"
```

### Claude Code

```sh
claude mcp add openfigura -- "$PWD/.venv/bin/openfigura-mcp"
```

### OpenCode

Merge the entry in `opencode.json` with your existing servers.

```json
{
  "mcp": {
    "openfigura": {
      "type": "local",
      "command": ["/absolute/path/OpenFigura/.venv/bin/openfigura-mcp"],
      "enabled": true
    }
  }
}
```

### Windows and other clients

For a client that accepts `mcpServers`, the equivalent Windows entry is

```json
{
  "mcpServers": {
    "openfigura": {
      "command": "C:\\projects\\OpenFigura\\.venv\\Scripts\\openfigura-mcp.exe",
      "args": []
    }
  }
}
```

Host configuration formats vary. The transport is stdio, with no port
or browser. If the client cannot host MCP, use its shell tool to run
`openfigura preflight /absolute/path/hero.png` and inspect `ok`, `errors`
and `warnings`. A zero exit code alone does not indicate acceptance.

## Load the Skill

For a host with a configurable skills directory, copy the entire
`skills/openfigura` folder into it or link the folder from the checkout.
Preserve the folder name and its `SKILL.md`. For example, on a Unix host
using a project-level `.agents/skills` directory:

```sh
mkdir -p /path/to/game/.agents/skills
ln -s "$PWD/skills/openfigura" /path/to/game/.agents/skills/openfigura
```

If your client only reads project instructions, point them at the Skill
file and the absolute command path. Confirm the client can see
`figura_preflight` and `figura_fullbody` or run the CLI help before asking
it to create a model.

## Call sequence

Each row shows the tool name and the arguments for one call. Use real
paths on the server. Replace TASK with the value returned by
`figura_new_task.task_root`. The CLI returns the equivalent path in `root`.

| Tool | Example arguments |
|---|---|
| `figura_backends` | `{}` |
| `figura_preflight` | `{"image_path":"/art/hero.png"}` |
| `figura_new_task` | `{"image_path":"/art/hero.png","out_dir":"/work/tasks"}` |
| `figura_generate` | `{"task_root":"TASK","backend":"pixal3d","seed":42,"dry_run":true}` |

Stop on input errors. Explain warnings and blockers. When the operator
wants inference and `would_proceed` is true, repeat the generation call
with `dry_run: false`. It blocks. Allow for backend and client timeouts.
After a disconnect, check the process and ledger before retrying.

| Tool | Example arguments |
|---|---|
| `figura_inspect` | `{"task_root":"TASK","artifact":"model.glb"}` |
| `figura_render` | `{"task_root":"TASK","facing":180,"samples":32}` |
| `figura_fullbody` | `{"task_root":"TASK","profile":"armor"}` |
| `figura_material_probe` | `{"task_root":"TASK","vision":false}` |
| `figura_material_plan` | `{"style":"jelly","clear":true}` |

The final row is an independent shader plan. It returns Principled socket
values without modifying a file. The optional `bounce` flag records a
motion request only. Use `humanoid` for people. The armor and humanoid
profiles require a compatible standing Pixal export. A cloth repair
instead needs a dressed Blender scene with separate objects, for example
`figura_cloth_repair` with
`{"task_root":"TASK","body":"Body","garments":["Coat"]}` on
`artifacts/model.blend`. Mesh names must come from that scene.

## Handoff and review

Give each writer its own task. Omit the name to generate a unique ID.
Share the absolute task root, input hash, selected artifact hash, requested
profile, diagnostic directory and outstanding failures with the next agent.
For a motion preview, read `audit.json` under the returned directory.
A failure may return only an error. Preserve the input and failed run.
`needs_review` requests inspection. `rejected` blocks promotion of this
candidate. Neither result is visual approval. Keep the human verdict tied
to the exact bytes it covers.

## Existing Studio tasks

The standalone UI, HTTP routes and scene controls are retired.
No task conversion is required. Open the existing root containing
`provenance.json` with `openfigura inspect TASK`. Render a static asset
with `openfigura render TASK --facing 180` for Pixal. Open a motion GLB
in Blender or use the [render recipe](fullbody-preview.md).
Do not run `new` on an existing folder. HTTP integrations should migrate
to MCP or CLI. The old browser timeline and chat have no server replacement.
