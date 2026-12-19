"""Customer view and real loopback order API, with no model downloads."""
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from threading import Thread

from run_presentation import MODEL_LOCK, load_archive, make_server, refund_status
from supportlab import customer


class CustomerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = load_archive()[0]
        cls.orders = customer.fixtures(cls.cases)

    def test_same_six_refund_records_and_purchase_status(self):
        self.assertEqual(len(self.orders), 10)
        for case in self.cases.values():
            record = case["order"]
            order = self.orders[record["order_id"]]
            self.assertEqual(order["return_case"], record["return_case"])
            self.assertEqual(customer.respond(order, "refund"), refund_status(record["return_case"])[1])
            self.assertIn("alındı", customer.respond(order, "purchase"))

    def test_unconfirmed_attempt_cannot_confirm_shipment_or_cash(self):
        order = self.orders["DEMO-1003"]
        for topic in ("purchase", "both", "shipment", "refund"):
            self.assertIn("doğrulanmadı", customer.respond(order, topic))

    def test_invalid_or_multiple_codes_never_fall_back_to_selected_order(self):
        with patch.object(customer, "classify") as model:
            for message in ("3101 ve 3102", "9999 iade", "31000 iade", "kod 123", "DEMO-99"):
                row = customer.chat(message, "3103", self.orders)
                self.assertEqual(row["code"], "")
                self.assertNotIn("record", row)
            model.assert_not_called()

    def test_topic_and_money_direction(self):
        with patch.object(customer, "ask_json", return_value=({"topic":"purchase"}, {})):
            self.assertEqual(customer.classify("Ödemeyi yaptım ama kargom nerede?"), "both")
            self.assertEqual(customer.classify("Ücret iadem hesabıma yattı mı?"), "refund")
            self.assertEqual(customer.classify("Yattı mı?"), "unclear")
            self.assertEqual(customer.classify("Siparişi iptal et"), "other")

    def test_handoff_only_when_the_code_and_topic_support_it(self):
        with patch("supportlab.chat_rag.semantic_search", return_value={"mode":"semantic", "sources":[]}), \
             patch.object(customer, "classify", side_effect=["refund","purchase","refund"]):
            result = customer.chat("DEMO-3106 İade geldi mi?", "3103", self.orders)
            self.assertTrue(result["reviewable"])
            self.assertEqual(result["record"]["order_id"], "DEMO-3106")
            self.assertRegex(result["answer"], "beklemede.*referans.*doğrulayamıyorum.*görevlisinin")
            self.assertFalse(customer.chat("Ödeme yaptım", "3106", self.orders)["reviewable"])
            self.assertFalse(customer.chat("İade", "1001", self.orders)["reviewable"])

    def test_chat_rejects_cross_origin_invalid_payload_and_concurrent_model(self):
        server = make_server(0)
        self.addCleanup(server.server_close)
        with patch.object(customer, "classify") as model:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            self.addCleanup(worker.join, 2)
            self.addCleanup(server.shutdown)
            origin = f"http://127.0.0.1:{server.server_port}"
            def post(message, site=origin):
                req = Request(origin + "/api/chat", data=json.dumps({"code":"3101","message":message}).encode(),
                              headers={"Origin":site,"Content-Type":"application/json"})
                return json.load(urlopen(req, timeout=3))
            for text, site, status in [("test","https://example.org",403), ("x"*401,origin,400), ("",origin,400)]:
                with self.assertRaises(HTTPError) as error:
                    post(text,site)
                self.assertEqual(error.exception.code,status)
            with MODEL_LOCK, self.assertRaises(HTTPError) as error:
                post("İadem ne durumda?")
            self.assertEqual(error.exception.code,409)
            self.assertEqual(post("3103")["code"],"3103")
            model.assert_not_called()

    def test_public_refund_outcomes(self):
        for i, expected in enumerate(("bekliyor", "başarısız", "tamamlandı", "eksik", "reddedilmedi", "uyuşmuyor"), 1):
            code = f"310{i}"
            order = self.orders["DEMO-" + code]
            result = customer.public_reply(dict(code=code, answer="private", topic=customer.TOPICS["refund"], record=order))
            self.assertIn(expected, result["answer"])
            self.assertNotRegex(result["answer"], "kurgu|DEMO|private|referans")

    def test_private_endpoints_are_absent(self):
        server = make_server(0)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        for path in ("api/demo", "api/inbox", "api/prova", "api/recorded", "api/phase", "api/search-version", "desk.js", "demo.js", "index.html"):
            with self.assertRaises(HTTPError) as error:
                urlopen(origin + "/" + path, timeout=3)
            self.assertEqual(error.exception.code, 404)
        for path in ("api/search", "api/run", "api/quick"):
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(origin + "/" + path, data=b"{}", headers={"Origin": origin}), timeout=3)
            self.assertEqual(error.exception.code, 404)
        self.assertEqual(set(json.load(urlopen(origin + "/api/products", timeout=3))), {"products", "ready"})

    def test_api_projects_only_public_fields(self):
        server = make_server(0)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        req = Request(origin + "/api/chat", data=b'{"message":"test"}',
                      headers={"Origin":origin,"Content-Type":"application/json"})
        row = dict(code="3101", verified="OK", answer="private", model="private", record={"secret": 1},
                   rag={"prompt":"private","status":"rejected"}, lookup={}, seconds=1)
        with patch.object(customer, "chat", return_value=row):
            self.assertEqual(json.load(urlopen(req,timeout=3)), {"answer":"OK", "code":"3101"})
        with patch.object(customer, "chat", side_effect=RuntimeError("private")):
            with self.assertRaises(HTTPError) as error:
                urlopen(req,timeout=3)
            self.assertNotIn(b"private", error.exception.read())
