import asyncio
import sys

import pytest

from dupliclean import mcp_server as m


@pytest.fixture
def allowed(tmp_path):
    m.ALLOWED[:] = [tmp_path.resolve()]
    yield tmp_path
    m.ALLOWED.clear()


def test_scope_enforced(allowed, tmp_path_factory):
    with pytest.raises(PermissionError):
        m.find_duplicates(str(tmp_path_factory.mktemp("elsewhere")))


def test_preview_then_confirm(allowed):
    (allowed / "a").write_bytes(b"zz")
    (allowed / "b").write_bytes(b"zz")
    assert m.find_duplicates(str(allowed))["wasted_bytes"] == 2
    prev = m.quarantine_duplicates(str(allowed), keep="first")
    assert prev["applied"] is False and (allowed / "b").exists()
    done = m.quarantine_duplicates(str(allowed), keep="first", confirm=True)
    assert done["applied"] and not (allowed / "b").exists()
    assert m.restore_quarantine(str(allowed))["applied"] is False
    assert m.restore_quarantine(str(allowed), confirm=True)["restored"] == 1


def test_stdio_handshake(tmp_path):
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def run():
        params = StdioServerParameters(command=sys.executable,
                                       args=["-m", "dupliclean.mcp_server", "--allow", str(tmp_path)])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return {t.name for t in (await s.list_tools()).tools}

    assert asyncio.run(run()) == {"find_duplicates", "quarantine_duplicates", "restore_quarantine"}


def test_tool_errors_carry_the_reason():
    """mcp 2.x reports only 'Error executing tool X' unless the failure is a ToolError; _safe keeps the real reason visible to clients."""
    import pytest
    from dupliclean.mcp_server import _safe

    def boom():
        raise PermissionError("/data is outside the authorized directories")
    with pytest.raises(Exception, match="PermissionError: /data is outside the authorized directories"):
        _safe(boom)()
    assert _safe(lambda: 5)() == 5
