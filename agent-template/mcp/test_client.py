"""Exercise the re-lab MCP server through the SDK's stdio client.

Run from a workspace that has bins/settle:
  cd ~/work/ex29e && ~/venvs/mcp/bin/python ~/ghidra-tutorial/agent-template/mcp/test_client.py
"""

import json
import os
import sys

import anyio

from mcp import ClientSession, StdioServerParameters, stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("RE_LAB_ROOT") or os.getcwd()


def show(title: str, result) -> None:
    print(f"\n=== {title}  (isError={result.is_error})")
    if result.structured_content is not None:
        print(json.dumps(result.structured_content, indent=2, ensure_ascii=False))
    else:
        for c in result.content:
            print(getattr(c, "text", c))


async def main() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[os.path.join(HERE, "re_lab.py")],
        env={"RE_LAB_ROOT": ROOT},
        cwd=ROOT,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print("server:", init.server_info.name)
            tools = await session.list_tools()
            for t in tools.tools:
                print(f"tool: {t.name}  ({len(t.description or '')} chars of description)")

            show(
                "run_cases settle 120000 card gold",
                await session.call_tool(
                    "run_cases",
                    {
                        "binary": "settle",
                        "cases": [
                            {"args": ["120000", "card", "gold"], "expect_stdout": "", "expect_exit": 0}
                        ],
                    },
                ),
            )
            for escape in ["../../etc/passwd", "/etc/passwd", "bins/../re_lab.py"]:
                show(
                    f"run_cases path escape {escape!r}",
                    await session.call_tool("run_cases", {"binary": escape, "cases": [{"args": []}]}),
                )
            show(
                "run_cases 51 cases (over the limit)",
                await session.call_tool("run_cases", {"binary": "settle", "cases": [{"args": []}] * 51}),
            )
            show(
                "check_addresses settle",
                await session.call_tool(
                    "check_addresses",
                    {
                        "binary": "settle",
                        "addresses": ["0x101238", "0x10123c", "0x1010c0", "0x102000", "0x500000", "zzz"],
                    },
                ),
            )
            show(
                "check_addresses path escape",
                await session.call_tool(
                    "check_addresses", {"binary": "../../etc/passwd", "addresses": ["0x101238"]}
                ),
            )


if __name__ == "__main__":
    anyio.run(main)
