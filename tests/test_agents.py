from unittest.mock import Mock, patch
import json
import unittest

from supportlab.api import demo_api
from supportlab.agents import run

PLAN = {"reason": "Sipariş ve şirket kuralı birlikte gerekli.", "clarification": "", "tasks": [
    {"agent": "orders", "instruction": "Sipariş durumunu getir."},
    {"agent": "knowledge", "instruction": "Teslim durumuna uygun iade/iptal kuralını bul."}]}
ORDER = {"use_tool": True, "note": "Sipariş kimliği verildi.", "arguments": {"order_id": "DEMO-1001"}}
KNOWLEDGE = {"use_tool": True, "note": "Önceki uzman teslim edilmediğini buldu.", "arguments": {"query": "kargo gecikti iptal iade"}}
DRAFT = {"answer_tr": "Teslim sonrası iade süresi başlamadı; iptal incelemeye gider [SHIP-01].",
         "source_ids": ["SHIP-01"], "handoff_required": True}
REVIEW = {"approved": True, "issue": "", **DRAFT}
META = {"live_call": False, "test_double": True}


class AgentFlowTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = demo_api()
        cls.url = cls.api.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.api.__exit__(None, None, None)

    async def test_full_delegation_uses_real_mcp_and_shares_order_evidence(self):
        model = Mock(side_effect=[(x, META) for x in [PLAN, ORDER, KNOWLEDGE, DRAFT, REVIEW]])
        result = await run("Siparişim gecikti, iade olur mu?", "DEMO-1001", self.url, model=model)
        self.assertEqual(model.call_count, 5)
        knowledge_input = json.loads(model.call_args_list[2].args[1])
        self.assertIn("ORDER:DEMO-1001", knowledge_input["shared"]["evidence"])
        self.assertEqual(result["semantic_review"], "model_approved_not_human_reviewed")
        self.assertFalse(result["handoff_draft"]["sent"])
        self.assertEqual([s["tool"] for s in result["trace"] if s["operation"] == "tools/call"],
                         ["get_order", "search_policy", "draft_handoff"])

    async def test_general_policy_plan_selects_only_knowledge_specialist(self):
        plan = {**PLAN, "tasks": [PLAN["tasks"][1]]}
        choice = {**KNOWLEDGE, "arguments": {"query": "iade koşulları"}}
        reply = {"answer_tr": "14 gün ve açılmamış ürün koşulu vardır [RET-01].", "source_ids": ["RET-01"], "handoff_required": False}
        model = Mock(side_effect=[(x, META) for x in [plan, choice, reply, {"approved": True, "issue": "", **reply}]])
        result = await run("Genel iade koşulları nedir?", "", self.url, model=model)
        self.assertEqual([s["tool"] for s in result["trace"] if s["operation"] == "tools/call"], ["search_policy"])
        self.assertIsNone(result["handoff_draft"])

    async def test_return_payment_plan_cannot_skip_policy_specialist(self):
        plan = {**PLAN, "tasks": [PLAN["tasks"][0]]}
        model = Mock(return_value=(plan, META))
        with patch("supportlab.agents.connect") as mcp:
            result = await run("Ücret iadem tamamlandı mı?", "DEMO-1015", self.url, model=model)
        mcp.assert_not_called()
        self.assertTrue(result["handoff_required"])
        self.assertEqual(model.call_count, 2)
        self.assertIn("birlikte gerekli", model.call_args.args[0])
        self.assertEqual(result["events"][-1]["status"], "stopped")
        self.assertEqual(model.call_args.args[2]["properties"]["tasks"]["minItems"], 2)

    async def test_empty_plan_returns_clarification_without_tool_or_reviewer(self):
        plan = {"reason": "Sipariş numarası eksik.", "tasks": [], "clarification": "Sipariş numaran nedir?"}
        model = Mock(return_value=(plan, META))
        with patch("supportlab.agents.connect") as mcp:
            result = await run("Siparişim nerede?", "", self.url, model=model)
        mcp.assert_not_called()
        self.assertEqual(result["answer_tr"], plan["clarification"])
        self.assertEqual(result["semantic_review"], "not_reviewed_or_not_approved")

    async def test_wrong_order_selected_by_model_is_not_executed(self):
        wrong = {**ORDER, "arguments": {"order_id": "DEMO-1002"}}
        model = Mock(side_effect=[(x, META) for x in [PLAN, wrong, wrong]])
        result = await run("Siparişim nerede?", "DEMO-1001", self.url, model=model)
        self.assertFalse(any(s["operation"] == "tools/call" for s in result["trace"]))
        self.assertTrue(result["handoff_required"])

    async def test_reviewer_rejection_never_approves_or_sends_the_draft(self):
        rejected = {**REVIEW, "approved": False, "issue": "Taslak kanıtla desteklenmiyor."}
        model = Mock(side_effect=[(x, META) for x in [PLAN, ORDER, KNOWLEDGE, DRAFT, rejected]])
        result = await run("Siparişim gecikti, iade olur mu?", "DEMO-1001", self.url, model=model)
        self.assertEqual(result["semantic_review"], "not_reviewed_or_not_approved")
        self.assertFalse(result["source_ids"])
        self.assertIsNone(result["handoff_draft"])

    async def test_bad_source_is_rejected_and_local_error_stays_visible(self):
        bad = {**DRAFT, "source_ids": ["MADE-UP"]}
        model = Mock(side_effect=[(x, META) for x in [PLAN, ORDER, KNOWLEDGE, bad, bad]])
        result = await run("Siparişim gecikti, iade olur mu?", "DEMO-1001", self.url, model=model)
        self.assertTrue(result["handoff_required"])
        self.assertEqual(result["source_ids"], [])
        self.assertEqual(result["events"][-1]["status"], "stopped")
        model = Mock(side_effect=[(PLAN, META), RuntimeError("yerel model kapalı")])
        with self.assertRaisesRegex(RuntimeError, "yerel model"):
            await run("Siparişim gecikti", "DEMO-1001", self.url, model=model)

    async def test_short_reviewer_checks_draft_without_generating_a_second_message(self):
        verdict = {k: v for k, v in REVIEW.items() if k != "answer_tr"}
        replies = iter([PLAN, ORDER, KNOWLEDGE, DRAFT, verdict])

        def model(instructions, data, schema, *, label):
            if label == "reviewer":
                self.assertNotIn("answer_tr", schema["properties"])
                self.assertEqual(json.loads(data)["draft"], DRAFT)
            return next(replies), META

        result = await run("İade mümkün mü?", "DEMO-1001", self.url, model=model)
        self.assertEqual(result["answer_tr"], DRAFT["answer_tr"])
        self.assertEqual(len(result["model_calls"]), 5)
        self.assertNotIn("answer_tr", next(s for s in result["trace"] if s.get("role") == "reviewer")["result"])

    async def test_analyst_messages_only_the_faulty_role_and_checks_the_retry(self):
        normal = [PLAN, ORDER, KNOWLEDGE, DRAFT, REVIEW]
        errors = [None, {**ORDER, "arguments": {"order_id": "DEMO-1002"}},
                  {**KNOWLEDGE, "arguments": {"query": ""}},
                  {**DRAFT, "source_ids": ["FAKE"]}, {**REVIEW, "approved": "yes"}]
        roles = ["coordinator_plan", "orders", "knowledge", "coordinator_draft", "reviewer"]
        for i, bad in enumerate(errors):
            with self.subTest(role=roles[i]):
                replies = normal[:i] + [bad] + normal[i:]
                model = Mock(side_effect=[(x, META) for x in replies])
                out = await run("Siparişim gecikti, iade olur mu?", "DEMO-1001", self.url, model=model)
                events = out["events"]
                messages = [e for e in events if e["role"] == "analyst"]
                self.assertEqual([e["status"] for e in messages], ["feedback", "resolved"])
                self.assertEqual([e["target"] for e in messages], [roles[i]] * 2)
                calls = model.call_args_list
                self.assertEqual(len(calls), 6)
                self.assertEqual(calls[i+1].kwargs["label"], roles[i])
                self.assertEqual([j for j,c in enumerate(calls) if messages[0]["message"] in c.args[0]], [i+1])
                self.assertNotIn("DEMO-", json.dumps(events))
                self.assertNotIn("Siparişim", json.dumps(events, ensure_ascii=False))
                self.assertEqual([s["arguments"]["order_id"] for s in out["trace"]
                                  if s.get("tool") == "get_order"], ["DEMO-1001"])
                self.assertEqual(out["answer_tr"], DRAFT["answer_tr"])

    async def test_analyst_allows_only_one_correction_in_a_request(self):
        replies = [PLAN, {}, ORDER, {}]
        model = Mock(side_effect=[(x, META) for x in replies])
        result = await run("Siparişim gecikti", "DEMO-1001", self.url, model=model)
        self.assertEqual(model.call_count, 4)
        self.assertEqual([e["status"] for e in result["events"] if e["role"] == "analyst"],
                         ["feedback", "resolved", "stopped"])
        self.assertTrue(result["handoff_required"])

    async def test_analyst_does_not_retry_an_mcp_outage(self):
        model = Mock(side_effect=[(PLAN, META), (ORDER, META)])
        with patch("supportlab.agents.call", side_effect=RuntimeError("down")) as tool:
            result = await run("Siparişim nerede?", "DEMO-1001", self.url, model=model)
        self.assertEqual(tool.await_count, 1)
        self.assertEqual(result["events"][-1]["status"], "stopped")
        self.assertTrue(result["handoff_required"])
