"""Three local support tools; this process never loads an LLM API key."""
import argparse
from typing import Any
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from .api import ORDER_ID
from .rag import semantic_search
from .workflow import fetch_order, load_policies


def create_server(api_url):
    server = MCPServer("SupportLab", version="0.1.0", log_level="ERROR")

    @server.tool(structured_output=True)
    def get_order(order_id: str) -> dict[str, Any]:
        """Read one fictional order from the local order HTTP API."""
        if not ORDER_ID.fullmatch(order_id):
            raise ToolError("invalid_demo_order_id")
        try:
            order = fetch_order(api_url, order_id)
        except (RuntimeError, ValueError):
            raise ToolError("order_api_unavailable") from None
        if order is None:
            raise ToolError("order_not_found")
        return {k: v for k, v in order.items() if k != "fixture_kind"}

    @server.tool(structured_output=True)
    def search_policy(query: str) -> dict[str, Any]:
        """Find relevant fictional policy passages and their source IDs."""
        if not query.strip() or len(query) > 2000:
            raise ToolError("invalid_policy_query")
        return semantic_search(query)

    @server.tool(structured_output=True)
    def draft_handoff(reason: str, evidence_ids: list[str], order_id: str | None = None) -> dict[str, Any]:
        """Prepare an unsent support draft; never sends messages or changes orders."""
        if not reason.strip() or len(reason) > 1000 or not evidence_ids:
            raise ToolError("handoff_reason_and_evidence_required")
        if any(x not in load_policies() for x in evidence_ids):
            raise ToolError("unknown_evidence_id")
        if order_id is not None and not ORDER_ID.fullmatch(order_id):
            raise ToolError("invalid_demo_order_id")
        return {"status": "draft_only", "order_id": order_id, "reason": reason,
                "source_ids": evidence_ids, "sent": False, "action_taken": "none"}

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", required=True)
    create_server(parser.parse_args().api_url).run(transport="stdio")
