"""Exercise the local MCP server using real stdio, without starting inference."""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def preview(image: Path, out: Path) -> dict:
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "openfigura.mcp_server"]
    )
    # Forward only the explicit Pixal runtime settings, never a provider key.
    import os
    server.env = {k: os.environ[k] for k in ("OPENFIGURA_PIXAL_RUNTIME", "OPENFIGURA_PIXAL_MODELS")
                  if k in os.environ}
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = {item.name for item in (await client.list_tools()).tools}

        async def invoke(name, **params):
            if name not in tools:
                raise RuntimeError(f"Missing tool: {name}")
            reply = await client.call_tool(name, params)
            if getattr(reply, "is_error", getattr(reply, "isError", False)):
                raise RuntimeError(reply.content[0].text)
            return json.loads(reply.content[0].text)

        check = await invoke("figura_preflight", image_path=str(image))
        if not check["ok"]:
            return {"preflight": check, "executed": False}
        task = await invoke("figura_new_task", image_path=str(image), out_dir=str(out))
        plan = await invoke("figura_generate", task_root=task["task_root"],
                            backend="pixal3d", seed=42, dry_run=True)
        return {"tool_count": len(tools), "task": task, "plan": plan}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--out", type=Path, default=Path("tasks"))
    args = parser.parse_args()
    result = asyncio.run(preview(args.image.resolve(), args.out.resolve()))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if "plan" not in result:
        sys.exit(1)
