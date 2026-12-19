from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from supportlab.api import demo_api, load_orders
from supportlab.agents import run
from supportlab.feedback import MEMORY, select_examples
from supportlab.rag import retrieve

QUESTION = "Ürün kontrolü uygun çıktı; para iadem tamamlandı mı?"


class FeedbackMemoryTests(unittest.TestCase):
    def setUp(self):
        self.order = load_orders()["DEMO-1015"]
        self.evidence = {p["id"]: p for p in retrieve(QUESTION)}
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "feedback.json"
        self.memory = json.loads(MEMORY.read_text())

    def tearDown(self):
        self.temp.cleanup()

    def select(self):
        self.path.write_text(json.dumps(self.memory))
        return select_examples(QUESTION, self.order, self.evidence, self.path)

    def test_approved_example_transfers_to_a_different_order_without_old_order_facts(self):
        self.order["order_id"] = "DEMO-2001"
        examples = self.select()
        self.assertEqual([e["id"] for e in examples], ["FB-001"])
        self.assertNotIn("DEMO-1015", json.dumps(examples))
        self.assertEqual(set(examples[0]["source_ids"]), {"RET-02", "REF-01"})

    def test_pending_or_test_partition_records_are_never_learning_memory(self):
        for field, value in [("status", "pending_review"), ("partition", "held_out"), ("approved_by", "")]:
            with self.subTest(field=field):
                self.memory = json.loads(MEMORY.read_text())
                self.memory["examples"][0][field] = value
                self.assertEqual(self.select(), [])

    def test_completed_failed_and_problem_returns_do_not_reuse_pending_payment_example(self):
        for number in [1016, 1017]:
            with self.subTest(number=number):
                self.order = load_orders()[f"DEMO-{number}"]
                self.assertEqual(self.select(), [])
        self.order = load_orders()["DEMO-1015"]
        self.order["return_case"]["payment"]["status"] = "failed"
        self.assertEqual(self.select(), [])

    def test_missing_current_record_and_unrelated_question_have_no_example(self):
        self.assertEqual(select_examples(QUESTION, None, self.evidence), [])
        self.assertEqual(select_examples(QUESTION, load_orders()["DEMO-1002"], self.evidence), [])
        self.assertEqual(select_examples("Garanti hangi arızaları kapsar?", self.order, self.evidence), [])

    def test_policy_change_or_missing_source_disables_the_old_example(self):
        original = deepcopy(self.evidence)
        for source_id in ["RET-02", "REF-01"]:
            with self.subTest(source=source_id):
                self.evidence = deepcopy(original)
                self.evidence[source_id]["text"] += " Yeni politika sürümü."
                self.assertEqual(self.select(), [])
                self.evidence = deepcopy(original)
                del self.evidence[source_id]
                self.assertEqual(self.select(), [])

    def test_malformed_memory_is_reported_instead_of_silently_retraining(self):
        self.path.write_text('{"examples": null}')
        with self.assertRaisesRegex(RuntimeError, "belleği okunamadı"):
            select_examples(QUESTION, self.order, self.evidence, self.path)


class FeedbackAgentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, enabled):
        reply = {"answer_tr": "Kontrol uygun; ödeme henüz tamamlanmadı [RET-02].",
                 "source_ids": ["RET-02"], "handoff_required": False}
        def model(instructions, data, schema, **kwargs):
            role = kwargs["label"]
            results = {
                "coordinator_plan": {"reason": "Sipariş ve politika birlikte gerekli.", "clarification": "", "tasks": [
                    {"agent": "orders", "instruction": "Güncel ödeme ve kontrol kaydını getir."},
                    {"agent": "knowledge", "instruction": "Kontrol ve ödeme politikasını bul."}]},
                "orders": {"use_tool": True, "note": "Siparişi kontrol et.", "arguments": {"order_id": "DEMO-1015"}},
                "knowledge": {"use_tool": True, "note": "Politikayı kontrol et.", "arguments": {"query": "Ürün kontrolü ve ücret iadesi"}},
                "coordinator_draft": reply, "reviewer": {"approved": True, "issue": "", **reply}}
            return results[role], {"test_double": True, "live_call": False}
        before = MEMORY.read_bytes()
        with demo_api() as url:
            calls = Mock(side_effect=model)
            result = await run(QUESTION, "DEMO-1015", url, model=calls,
                               feedback_path=MEMORY if enabled else None)
        self.assertEqual(MEMORY.read_bytes(), before)
        self.assertEqual(calls.call_count, 5)
        inputs = {c.kwargs["label"]: json.loads(c.args[1]) for c in calls.call_args_list}
        return result, inputs

    async def test_memory_reaches_draft_and_reviewer_after_actual_mcp_evidence(self):
        result, inputs = await self.exercise(True)
        self.assertEqual(result["feedback_example_ids"], ["FB-001"])
        self.assertNotIn("reviewed_examples", inputs["coordinator_plan"])
        self.assertNotIn("reviewed_examples", inputs["knowledge"]["shared"])
        self.assertEqual(inputs["coordinator_draft"]["reviewed_examples"][0]["id"], "FB-001")
        self.assertEqual(inputs["reviewer"]["shared"]["reviewed_examples"][0]["id"], "FB-001")
        self.assertEqual(inputs["coordinator_draft"]["evidence"]["ORDER:DEMO-1015"]["return_case"]["payment"]["status"], "pending")
        self.assertNotIn("return_summary", inputs["coordinator_draft"]["evidence"]["ORDER:DEMO-1015"])
        self.assertEqual(result["semantic_review"], "model_approved_not_human_reviewed")

    async def test_baseline_has_the_same_current_evidence_without_memory(self):
        result, inputs = await self.exercise(False)
        self.assertFalse(result["feedback_enabled"])
        self.assertEqual(result["feedback_example_ids"], [])
        self.assertNotIn("reviewed_examples", inputs["coordinator_draft"])
        self.assertIn("RET-02", inputs["coordinator_draft"]["evidence"])
