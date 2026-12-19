"""Launch only our known local server, discover its tools, and call them."""
from contextlib import asynccontextmanager
from pathlib import Path
import sys
from mcp import Client, StdioServerParameters
from .api import ORDER_ID
from .rag import INSTRUCTIONS, SearchUnavailable, context_from_data


@asynccontextmanager
async def connect(api_url):
    process = StdioServerParameters(command=sys.executable,
        args=["-m", "supportlab.mcp_server", "--api-url", api_url],
        env={"PYTHONPATH": str(Path(__file__).resolve().parents[1])})
    try:
        async with Client(process, read_timeout_seconds=10) as client:
            yield client
    except ExceptionGroup as group:
        error = group
        while isinstance(error, ExceptionGroup) and len(error.exceptions) == 1:
            error = error.exceptions[0]
        if isinstance(error, RuntimeError):
            raise error from None
        raise RuntimeError("MCP bağlantısı veya araç çağrısı tamamlanamadı; insan incelemesi gerekli.") from None
    except TimeoutError:
        raise RuntimeError("MCP bağlantısı veya araç çağrısı tamamlanamadı; insan incelemesi gerekli.") from None


async def call(client, tool, **arguments):
    result = await client.call_tool(tool, arguments)
    if result.is_error or not isinstance(result.structured_content, dict):
        raise RuntimeError("MCP aracı sonuç veremedi: " + tool)
    if tool == "search_policy" and result.structured_content.get("mode") == "unavailable":
        raise SearchUnavailable("Semantik arama kullanılamıyor. Yerel embedding modelini ve dizini kontrol edin.")
    return result.structured_content


async def preview(question, order_id, api_url, as_of="2026-11-18"):
    if not order_id or not ORDER_ID.fullmatch(order_id):
        raise RuntimeError("Önce geçerli bir örnek sipariş numarası gerekli.")
    async with connect(api_url) as client:
        tools = (await client.list_tools()).tools
        sources = (await call(client, "search_policy", query=question))["sources"]
        if not sources:
            raise RuntimeError("İlgili politika bulunamadı; insan incelemesi gerekli.")
        order = await call(client, "get_order", order_id=order_id)
        protocol = client.protocol_version
    context = context_from_data(question, order_id, order, sources, as_of)
    return {"mode": "mcp_preview_no_model_call", "transport": "stdio",
            "server": "SupportLab", "protocol_version": protocol,
            "tools": [t.model_dump(mode="json", by_alias=True) for t in tools],
            "trace": [{"operation": "tools/list", "tools": [t.name for t in tools]},
                      {"operation": "tools/call", "tool": "search_policy"},
                      {"operation": "tools/call", "tool": "get_order"}],
            "instructions": INSTRUCTIONS, "context": context,
            "model_call": {"live_call": False}}
