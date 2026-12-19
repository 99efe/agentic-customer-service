import hashlib
import json
import unittest
from unittest.mock import patch

from mcp.client.stdio import get_default_environment
from supportlab.api import DATA, demo_api, make_server
from supportlab.mcp_client import connect, preview
from supportlab.rag import prepare


class MCPIntegrationTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = demo_api()
        cls.url = cls.api.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.api.__exit__(None, None, None)

    async def test_real_subprocess_negotiates_protocol_and_discovers_three_tools(self):
        async with connect(self.url) as client:
            tools = (await client.list_tools()).tools
            server_name, protocol = client.server_info.name, client.protocol_version
        by_name = {tool.name: tool for tool in tools}
        self.assertEqual(server_name, "SupportLab")
        self.assertTrue(protocol)
        self.assertEqual(set(by_name), {"get_order", "search_policy", "draft_handoff"})
        self.assertIn("order_id", by_name["get_order"].input_schema["required"])
        self.assertIn("query", by_name["search_policy"].input_schema["required"])

    async def test_mcp_data_matches_direct_http_and_document_context_for_two_orders(self):
        for order in ["DEMO-1001", "DEMO-1002"]:
            with self.subTest(order=order):
                question = "Siparişimi iade edebilir miyim?"
                direct = prepare(question, order, self.url)
                result = await preview(question, order, self.url)
                self.assertEqual(result["context"], direct)
                self.assertFalse(result["model_call"]["live_call"])
                self.assertEqual(result["transport"], "stdio")
                self.assertEqual([step["operation"] for step in result["trace"]],
                                 ["tools/list", "tools/call", "tools/call"])

    async def test_bad_missing_and_unknown_order_arguments_are_tool_errors(self):
        async with connect(self.url) as client:
            results = [await client.call_tool("get_order", arguments) for arguments in
                       [{}, {"order_id": "../../.env"}, {"order_id": 12}, {"order_id": "DEMO-9999"}]]
        self.assertTrue(all(result.is_error for result in results))

    async def test_handoff_is_only_a_draft_and_does_not_change_fixture_files(self):
        files = [DATA / "orders.json", DATA / "policies.json"]
        before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in files]
        async with connect(self.url) as client:
            good = await client.call_tool("draft_handoff", {"order_id": "DEMO-1001",
                "reason": "Kargo incelemesi gerekiyor.", "evidence_ids": ["SHIP-01"]})
            bad = await client.call_tool("draft_handoff", {"reason": "İnceleme", "evidence_ids": ["MADE-UP"]})
        self.assertFalse(good.is_error)
        self.assertEqual(good.structured_content["status"], "draft_only")
        self.assertFalse(good.structured_content["sent"])
        self.assertEqual(good.structured_content["action_taken"], "none")
        self.assertTrue(bad.is_error)
        self.assertEqual(before, [hashlib.sha256(p.read_bytes()).hexdigest() for p in files])

    async def test_conflicting_order_data_is_rejected_before_model_use(self):
        with patch("supportlab.local_llm.urlopen") as model, self.assertRaises(RuntimeError):
            await preview("Siparişimi iade edebilir miyim?", "DEMO-1008", self.url)
        model.assert_not_called()

    async def test_unrelated_question_is_rejected_without_a_model_call(self):
        with patch("supportlab.local_llm.urlopen") as model, self.assertRaises(RuntimeError):
            await preview("Garanti hangi arızaları karşılıyor?", "DEMO-1002", self.url)
        model.assert_not_called()

    async def test_order_api_outage_is_an_error_not_a_fabricated_order(self):
        server = make_server()
        unavailable_url = f"http://127.0.0.1:{server.server_port}"
        server.server_close()
        async with connect(unavailable_url) as client:
            result = await client.call_tool("get_order", {"order_id": "DEMO-1001"})
        self.assertTrue(result.is_error)
        self.assertNotIn('"status": "delivered"', json.dumps(result.model_dump(mode="json")))

    def test_sdk_child_environment_does_not_inherit_llm_credentials(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "unit-test-secret-not-real"}):
            child_env = get_default_environment()
        self.assertNotIn("OPENAI_API_KEY", child_env)
