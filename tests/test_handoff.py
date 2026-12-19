"""Local handoff tests. Queue lives in an isolated temporary directory."""
import json
from pathlib import Path
import tempfile
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from run_presentation import load_archive, make_server
from supportlab import customer, handoff


class Routing(TestCase):
    orders = customer.fixtures(load_archive()[0])

    def test_unknown_or_ambiguous_no_order_lookup(self):
        with patch.object(customer, "fetch_order") as get, patch.object(customer, "ask_json") as llm:
            for message in ("Garanti sürem ne kadar?", "Yetkiliye bağlayın", "Kartımdan iki kere çekildi", "Yattı mı?"):
                result = customer.public_reply(customer.chat(message, "", self.orders))
                self.assertTrue(result["offer"])
                self.assertNotIn("record", result)
            llm.assert_not_called()
            get.assert_not_called()

    def test_classifier_mismatch_cannot_confirm_a_delivery(self):
        with patch.object(customer, "ask_json", return_value=({"topic":"shipment"}, {})):
            self.assertEqual(customer.classify("Mağazanız pazar günü açık mı?"), "other")
            self.assertEqual(customer.classify("İade istemiyorum, kargom nerede?"), "shipment")
        for topic in ("unclear","other"):
            with patch.object(customer, "ask_json", return_value=({"topic":topic}, {})):
                self.assertEqual(customer.classify("Kartımda bir sorun var"), topic)

    def test_no_policy_keeps_verified_status_and_offers_support(self):
        with patch.object(customer, "classify", return_value="refund"), \
             patch.object(customer, "explain", return_value=({}, {"status":"no_source"})):
            reply = customer.public_reply(customer.chat("İadem?", "3101", self.orders))
            self.assertEqual(set(reply), {"code","answer","offer"})
            self.assertIn("bekliyor", reply["answer"])

    def test_amount_is_not_the_order_to_handoff(self):
        for price in ("1002 TL", "₺1002", "1002,50 lira"):
            result = customer.chat(price + " ödedim, faturamı istiyorum", "3101", self.orders)
            self.assertTrue(result["offer"])
            self.assertEqual(result["code"], "3101")


class Handoff(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(handoff, "DB", Path(folder.name)/"temporary.sqlite3"))
        self.key = "b" * 32
        self.request = dict(id=self.key, message="Garanti süresi?", code="3101")

    def test_consent_is_separate_and_reply_is_scoped(self):
        shop, desk = self.server(False), self.server(True)
        self.assertTrue(shop("chat", {"code":"3101","message":"Garanti süresi?"})["offer"])
        self.assertEqual(desk("requests")["requests"], [])
        for _ in range(2):
            self.assertTrue(shop("handoff",self.request)["queued"])
        self.assertEqual(desk("requests")["requests"],[self.request])
        self.assertFalse(shop("handoff/status",{"id":"a"*32})["active"])
        answer = dict(id=self.key,answer="Belgenizi kontrol edelim.")
        self.assertTrue(desk("reply",answer)["sent"])
        self.assertFalse(desk("reply",answer)["sent"])
        self.assertEqual(shop("handoff/status",{"id":self.key})["answer"],answer["answer"])
        self.assertEqual(desk("requests")["requests"],[])
        shop("handoff/close", {"id":self.key})
        self.assertFalse(shop("handoff/status", {"id":self.key})["active"])

    def test_separate_roles_origin_and_validation(self):
        shop, desk = self.server(False), self.server(True)
        for server,path,data,status in [(shop,"requests",None,404),(shop,"reply",self.request,404),
                                       (desk,"handoff",self.request,404),(desk,"handoff/status",self.request,404),
                                       (shop,"handoff",dict(self.request,code="9999"),400),
                                       (shop,"handoff",dict(self.request,message=" "),400),
                                       (shop,"handoff/status",{"id":"short"},400)]:
            with self.assertRaises(HTTPError) as error:
                server(path,data)
            self.assertEqual(error.exception.code,status)
        with self.assertRaises(HTTPError) as error:
            shop("handoff",self.request,"https://example.org")
        self.assertEqual(error.exception.code,403)

    def test_expired_request_no_longer_visible(self):
        with patch.object(handoff, "time",return_value=0):
            handoff.exchange("create",self.request,customer.PRODUCTS)
        self.assertEqual(handoff.exchange("list",{},customer.PRODUCTS)["requests"],[])

    def server(self, staff):
        server = make_server(0,staff=staff)
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        origin = "http://127.0.0.1:" + str(server.server_port)
        def call(path, body=None, site=origin):
            data = None if body is None else json.dumps(body).encode()
            request = Request(origin+"/api/"+path,data=data,
                              headers={"Origin":site,"Content-Type":"application/json"})
            return json.load(urlopen(request,timeout=4))
        return call
