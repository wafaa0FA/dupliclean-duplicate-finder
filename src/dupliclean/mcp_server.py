"""Optional MCP server (stdio): pip install "dupliclean[mcp]"; run `dupliclean-mcp --allow DIR`.

Duplicates are only ever quarantined (reversible) and only with confirm=true. No permanent delete tool is exposed.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from . import core

ALLOWED: list[Path] = []


def _check(folder: str) -> Path:
    p = Path(folder).resolve()
    if not ALLOWED:
        raise ValueError("no allowed directories configured (use --allow)")
    if not any(p == r or r in p.parents for r in ALLOWED):
        raise PermissionError(f"{p} is outside the authorized directories")
    return p


def find_duplicates(folder: str, min_size: int = 1) -> dict:
    """Scan a folder and return duplicate groups plus potential savings in bytes. Read-only."""
    r = core.scan([_check(folder)], min_size)
    return {"scanned": r["scanned"], "group_count": len(r["groups"]),
            "wasted_bytes": r["wasted_bytes"], "groups": r["groups"][:50]}


def quarantine_duplicates(folder: str, keep: str = "oldest", confirm: bool = False) -> dict:
    """Move duplicate copies into a reversible quarantine. Requires confirm=true; otherwise a preview."""
    p = _check(folder)
    plan = core.plan_cleanup(core.scan([p]), keep)
    if not confirm:
        return {"applied": False, "would_remove": len(plan), "would_free_bytes": sum(x["size"] for x in plan),
                "plan": plan[:100]}
    return {"applied": True, **core.quarantine(p, plan)}


def restore_quarantine(folder: str, run_id: str | None = None, confirm: bool = False) -> dict:
    """Restore a quarantine run. Requires confirm=true."""
    p = _check(folder)
    if not confirm:
        return {"applied": False, "message": "Set confirm=true to restore."}
    return {"applied": True, **core.restore(p, run_id)}


def _safe(fn):
    """Report the real reason a tool failed (e.g. 'outside the authorized directories') instead of a generic error."""
    import functools
    try:
        from mcp.server.fastmcp.exceptions import ToolError
    except ImportError:
        from mcp.server.mcpserver.exceptions import ToolError

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ToolError:
            raise
        except Exception as e:  # noqa: BLE001 - deliberately broad: every failure becomes a readable tool error
            raise ToolError(f"{type(e).__name__}: {e}") from None
    return wrapper


def main() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        from mcp.server.mcpserver import MCPServer as FastMCP
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow", action="append", default=[])
    a = ap.parse_args()
    env = [x for x in os.environ.get("DUPLICLEAN_ALLOWED_DIRS", "").split(os.pathsep) if x]
    ALLOWED[:] = [Path(x).resolve() for x in a.allow + env]
    mcp = FastMCP("dupliclean")
    for fn in (find_duplicates, quarantine_duplicates, restore_quarantine):
        mcp.tool()(_safe(fn))
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
