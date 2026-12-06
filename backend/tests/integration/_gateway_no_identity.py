"""Test-only MCP gateway that does NOT announce a valid identity (pid/ppid) (Issue #22).

Selected by `NO_IDENTITY_MODE`:
- `absent`: FastMCP without `instructions`;
- `not-json`: `instructions="not json"`;
- `invalid-values`: JSON with pid/ppid that are not positive integers.

The tool `case_narrate` is trivial; when `NO_IDENTITY_MARKER` is set it writes that file, so
a test can prove that the tool was never called. Runs over stdio as a plain script.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

MODE = os.environ.get("NO_IDENTITY_MODE", "absent")
MARKER = os.environ.get("NO_IDENTITY_MARKER")

_INSTRUCTIONS: dict[str, str | None] = {
    "absent": None,
    "not-json": "not json",
    "invalid-values": '{"pid":"abc","ppid":-5}',
}

mcp = FastMCP(
    "test-gateway-no-identity",
    instructions=_INSTRUCTIONS.get(MODE),
    log_level="WARNING",
)


@mcp.tool()
async def case_narrate(request: dict[str, Any], timeout_s: float, seed: int) -> dict[str, Any]:
    if MARKER:
        Path(MARKER).write_text("called", encoding="utf-8")
    return {"content": "{}", "meta": {}}


if __name__ == "__main__":
    mcp.run("stdio")
