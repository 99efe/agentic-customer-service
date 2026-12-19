from copy import deepcopy
import unittest

from supportlab.api import demo_api, load_orders
from supportlab.mcp_client import preview
from supportlab.rag import prepare
from supportlab.workflow import run_case


def case(stage="inspected", inspection="passed", payment="not_started", **changes):
    record = {"stage": stage, "inspection": inspection, "inspector": "DEMO-STAFF",
              "reason": None, "payment": {"status": payment, "reference": None}}
    record.update(changes)
    order = deepcopy(load_orders()["DEMO-1006"])
    order["return_case"] = record
    return order


class ReturnFlowTests(unittest.TestCase):
    def result(self, order):
        with demo_api(orders={order["order_id"]: order}) as url:
            return run_case("İademin ve ücret iademin durumu nedir?", order["order_id"], url)

    def test_opening_product_does_not_automatically_block_the_request(self):
        order = load_orders()["DEMO-1006"]
        self.assertFalse(order["unopened"])
        result = self.result(order)
        self.assertEqual(result["decision"], "return_request_available")
        self.assertIn("görevli kontrolü", result["answer_tr"])

    def test_receipt_requires_staff_inspection_before_approval(self):
        for stage, expected in [("requested", "awaiting_return"), ("received", "awaiting_inspection")]:
            with self.subTest(stage=stage):
                result = self.result(case(stage, None, inspector=None))
                self.assertEqual(result["decision"], expected)
                self.assertNotEqual(result["decision"], "refund_verified")

    def test_passed_inspection_is_not_payment_confirmation(self):
        for status, expected in [("not_started", "refund_ready"), ("pending", "refund_pending")]:
            with self.subTest(status=status):
                result = self.result(case(payment=status))
                self.assertEqual(result["decision"], expected)
                self.assertFalse(result["handoff_required"])
                self.assertEqual(result["action_taken"], "none")
                self.assertIn("henüz", result["answer_tr"].casefold())

    def test_unknown_missing_or_conflicting_payment_requires_review(self):
        for payment, explanation in [
                ({}, "durum bilgisi kayıtta eksik"),
                (None, "durum bilgisi kayıtta eksik"),
                ({"status": "unknown", "reference": None}, "durumu tanınmıyor"),
                ({"status": "pending", "reference": "DEMO-REF-1006"}, "beklemede görünüyor ama"),
                ({"status": "succeeded", "reference": None}, "işlem referansı eksik")]:
            with self.subTest(payment=payment):
                order = case()
                order["return_case"]["payment"] = payment
                result = self.result(order)
                self.assertEqual(result["decision"], "conflicting_order_data")
                self.assertTrue(result["handoff_required"])
                self.assertEqual(result["action_taken"], "none")
                self.assertIn(explanation, result["answer_tr"])

    def test_problem_records_reason_and_escalates_without_automatic_rejection(self):
        result = self.result(case(inspection="needs_review", reason="Kutuda parça eksik"))
        self.assertEqual(result["decision"], "return_needs_review")
        self.assertTrue(result["handoff_required"])
        self.assertIn("Kutuda parça eksik", result["answer_tr"])
        self.assertIn("otomatik ret", result["answer_tr"])

    def test_missing_inspection_reason_or_inspector_is_not_trusted(self):
        bad_reference = case(inspection="needs_review", reason="Eksik ürün")
        bad_reference["return_case"]["payment"]["reference"] = "DEMO-REF-1006"
        for order in [case(inspector=""), case(inspection="needs_review"),
                      bad_reference,
                      case(stage="received", inspection=None, inspector=None, payment="pending")]:
            with self.subTest(order=order):
                self.assertEqual(self.result(order)["decision"], "conflicting_order_data")

    def test_completed_payment_needs_both_passed_inspection_and_reference(self):
        self.assertEqual(self.result(case(payment="succeeded"))["decision"], "conflicting_order_data")
        bad = case(inspection="needs_review", reason="Eksik ürün")
        bad["return_case"]["payment"] = {"status": "succeeded", "reference": "DEMO-REF-1006"}
        self.assertEqual(self.result(bad)["decision"], "conflicting_order_data")
        good = case()
        good["return_case"]["payment"] = {"status": "succeeded", "reference": "DEMO-REF-1006"}
        result = self.result(good)
        self.assertEqual(result["decision"], "refund_verified")
        self.assertIn("DEMO-REF-1006", result["answer_tr"])
        self.assertEqual(result["action_taken"], "none")

    def test_failed_payment_is_escalated_and_rag_keeps_the_actual_state(self):
        order = case(payment="failed")
        with demo_api(orders={order["order_id"]: order}) as url:
            result = run_case("Ücret iadem?", order["order_id"], url)
            context = prepare("Ürün kontrolü ve ücret iadesi", order["order_id"], url)
        self.assertEqual(result["decision"], "refund_payment_review")
        self.assertTrue(result["handoff_required"])
        self.assertEqual(context["order"]["return_case"]["payment"]["status"], "failed")
        self.assertEqual(context["order"]["return_summary"]["decision"], "refund_payment_review")


class ReturnMCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_mcp_keeps_inspection_and_payment_evidence_separate(self):
        order = case(payment="pending")
        with demo_api(orders={order["order_id"]: order}) as url:
            result = await preview("Ürün kontrolü ve ücret iadesi", order["order_id"], url)
        facts = result["context"]["order"]
        self.assertEqual(facts["return_case"]["inspection"], "passed")
        self.assertEqual(facts["return_case"]["payment"]["status"], "pending")
        self.assertEqual(facts["return_summary"]["decision"], "refund_pending")
        self.assertIn("RET-02", [p["id"] for p in result["context"]["sources"]])
        self.assertFalse(result["model_call"]["live_call"])
