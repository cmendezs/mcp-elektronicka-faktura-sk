"""Tools as an MCP client sees them."""

from __future__ import annotations

import asyncio
import subprocess
import sys

import pytest
from fastmcp import Client

from mcp_elektronicka_faktura_sk.server import TOOLS, mcp
from mcp_elektronicka_faktura_sk.tools.scope import sk__get_scope
from tests.conftest import ROOT, payload


@pytest.mark.usefixtures("stub_bis")
async def test_tools_work_through_a_client() -> None:
    async with Client(mcp.mcp) as client:
        names = {t.name for t in await client.list_tools()}
        assert {t.__name__ for t in TOOLS} <= names
        assert "peppol_lookup_participant" in names

        scope = await client.call_tool("sk__get_scope", {})
        assert scope.structured_content["supported_document_types"] == ["380", "381", "384"]

        # Concurrent calls share the compiled rules.
        results = await asyncio.gather(
            *(client.call_tool("sk__build_invoice", {"invoice": payload()}) for _ in range(8))
        )
        assert all(r.structured_content["ready_for_provider"] for r in results)
        xml = results[0].structured_content["xml"]

        parsed = await client.call_tool("sk__parse_invoice", {"xml": xml})
        assert parsed.structured_content["invoice"]["invoice_number"] == "2027/001"
        checked = await client.call_tool("sk__validate_invoice", {"xml": xml})
        assert checked.structured_content["valid"] is True


async def test_refusal_reaches_the_client() -> None:
    async with Client(mcp.mcp) as client:
        result = await client.call_tool(
            "sk__build_invoice",
            {"invoice": payload(currency_code="CZK")},
            raise_on_error=False,
        )
        assert result.is_error
        assert "other than EUR" in result.content[0].text


def test_scope_states_the_limits() -> None:
    scope = sk__get_scope()
    assert any("certified provider" in item for item in scope.out_of_scope)
    assert str(scope.regime.tolerance_until) == "2027-06-30"


def test_server_process_exits_cleanly() -> None:
    """Saxon aborts the process at exit when a worker thread created it."""
    script = (
        "import asyncio\n"
        "from fastmcp import Client\n"
        "from mcp_elektronicka_faktura_sk.server import mcp\n"
        "from tests.conftest import payload\n"
        "async def main():\n"
        "    async with Client(mcp.mcp) as client:\n"
        "        await client.call_tool('sk__build_invoice', {'invoice': payload()})\n"
        "asyncio.run(main())\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stderr[-500:]
