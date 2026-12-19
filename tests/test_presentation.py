from contextlib import contextmanager
import json
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from run_presentation import check_return_reply, load_archive, make_server


class PresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.recorded, cls.groups = load_archive()

    def test_recorded_metrics_keep_pilot_separate(self):
        self.assertEqual([len(group["rows"]) for group in self.groups], [3, 15])
        self.assertEqual(sum(row["matched_rule"] for row in self.groups[1]["rows"]), 15)
        self.assertEqual(self.recorded["P01", "memory_on"]["memory"][0]["id"], "FB-001")
        self.assertIn("çelişkili veya eksik", self.recorded["P06", "memory_on"]["answer"])

    def test_guard_preserves_distinct_record_failures_and_verified_reference(self):
        reply = {"question": "Ücret iadem tamamlandı mı?", "answer_tr": "İnceleme gerekli.",
                 "source_ids": [], "handoff_required": True, "review": None,
                 "handoff_draft": None, "trace": [], "evidence": {}}
        for case_id, phrase, handoff in [
            ("P02", "başarısız", True), ("P03", "DEMO-REF-3103", False),
            ("P04", "durum bilgisi kayıtta eksik", True), ("P06", "referans da var", True),
        ]:
            with self.subTest(case_id=case_id):
                result = check_return_reply(reply, self.cases[case_id]["order"])
                self.assertIn(phrase, result["answer_tr"])
                self.assertEqual(result["handoff_required"], handoff)
                self.assertTrue(result["record_guard"])

    @contextmanager
    def server(self):
        with make_server(0, staff=True) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                thread.join(timeout=2)

    def test_browser_routes_allow_archives_and_block_untrusted_writes(self):
        with self.server() as origin, patch("run_presentation.run_local") as run:
            with urlopen(origin + "/api/recorded?case=P02&mode=memory_on") as response:
                self.assertTrue(json.load(response)["handoff"])
            with self.assertRaises(HTTPError) as blocked:
                urlopen(Request(origin + "/api/run", data=b"{}",
                                headers={"Content-Type": "application/json", "Origin": "https://example.com"}))
            self.assertEqual(blocked.exception.code, 403)
            with self.assertRaises(HTTPError) as hidden:
                urlopen(origin + "/.env")
            self.assertEqual(hidden.exception.code, 404)
            run.assert_not_called()

    def test_labeled_rehearsal_is_separate_from_old_archive(self):
        with self.server() as origin, patch("run_presentation.run_local") as run:
            for key, case in self.cases.items():
                with urlopen(origin + "/api/rehearsal?case=" + key) as response:
                    row = json.load(response)
                    self.assertEqual(row["order_id"], case["order"]["order_id"])
                    self.assertEqual(row["question"], case["question"])
                    self.assertEqual(row["handoff"], case["reference"]["handoff_required"])
                    self.assertIn("Kayıtlı", row["label"])
                    if key == "P06":
                        self.assertIn("referans", row["answer"])
                    if key == "P04":
                        self.assertIn("eksik", row["answer"])
            with self.assertRaises(HTTPError) as bad:
                urlopen(origin + "/api/rehearsal?case=invalid")
            self.assertEqual(bad.exception.code, 404)
            run.assert_not_called()

    def test_mixed_order_numbers_do_not_reach_model(self):
        with self.server() as origin, patch("run_presentation.run_local") as run:
            payload = {"case":"P01", "question":"DEMO-3106 için iade ne durumda?", "memory":True}
            req = Request(origin + "/api/run", data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json", "Origin": origin})
            with self.assertRaises(HTTPError) as mismatch:
                urlopen(req)
            self.assertEqual(mismatch.exception.code, 400)
            run.assert_not_called()

    def test_offline_export_is_current(self):
        from scripts.build_offline import ROOT, render
        saved = (ROOT / "demo/Kayitli_Demo.html").read_text()
        self.assertEqual(saved, render())
        self.assertNotIn("await fetch(", saved)

    def test_short_payment_questions_also_use_the_order_guard(self):
        for wording in ("Param yattı mı?", "Ücretim geri yatırıldı mı?", "Hesabıma yattı mı?"):
            result = check_return_reply(
                {"question": wording, "evidence": {}, "trace": [], "answer_tr": "İnceleyelim."},
                self.cases["P01"]["order"])
            self.assertIn("bekliyor", result["answer_tr"])
            self.assertFalse(result["handoff_required"])

    def test_every_archive_answer_matches_its_question_and_variant(self):
        self.assertEqual(len(self.recorded), 18)
        for (key, version), row in self.recorded.items():
            case = self.cases[key]
            self.assertEqual(row["order_id"], case["order"]["order_id"])
            self.assertEqual(row["question"], case["question"])
            self.assertEqual(row["mode"], version)

    def test_payment_reference_and_number_variants_cannot_cross_orders(self):
        with self.server() as origin, patch("run_presentation.run_local") as run:
            for number in ("DEMO-REF-3106", "DEMO 3106", "demo–3106", "3106", "DEMO-3101 ve 3106"):
                with self.subTest(number=number), self.assertRaises(HTTPError) as bad:
                    self.submit(origin, number + " iadem nerede?")
                self.assertEqual(bad.exception.code, 400)
            run.assert_not_called()

    def submit(self, origin, question):
        body = json.dumps({"case": "P01", "question": question, "memory": True}).encode()
        req = Request(origin + "/api/run", data=body,
                      headers={"Content-Type": "application/json", "Origin": origin})
        with urlopen(req) as response:
            return json.load(response)

    def test_service_failure_releases_lock_and_archive_remains_available(self):
        with self.server() as origin, patch("run_presentation.local_available", return_value=True), \
             patch("run_presentation.run_local", side_effect=[OSError("internal detail"), {"ok": True}]):
            with self.assertRaises(HTTPError) as bad:
                self.submit(origin, "Param yattı mı?")
            self.assertEqual(bad.exception.code, 503)
            self.assertNotIn("internal detail", json.load(bad.exception)["error"])
            with urlopen(origin + "/api/rehearsal?case=P03") as response:
                self.assertEqual(json.load(response)["order_id"], "DEMO-3103")
            self.assertTrue(self.submit(origin, "Param yattı mı?")["ok"])

    def test_status_and_parallel_submission(self):
        from run_presentation import MODEL_LOCK
        with self.server() as origin, patch("run_presentation.local_available", return_value=True), \
             patch("run_presentation.run_local") as run, MODEL_LOCK:
            with urlopen(origin + "/api/status") as response:
                self.assertTrue(json.load(response)["local_available"])
            with self.assertRaises(HTTPError) as busy:
                self.submit(origin, "Param yattı mı?")
            self.assertEqual(busy.exception.code, 409)
            run.assert_not_called()

    def test_one_missing_record_does_not_disable_other_experiments(self):
        with self.server() as origin, patch("run_presentation.rehearsal", side_effect=FileNotFoundError):
            with self.assertRaises(HTTPError) as unavailable:
                urlopen(origin + "/api/rehearsal?case=P01")
            self.assertEqual(unavailable.exception.code, 503)
            with urlopen(origin + "/api/recorded?case=P01&mode=single_agent") as response:
                self.assertEqual(json.load(response)["mode"], "single_agent")

    def test_failed_payment_does_not_advise_waiting_even_with_correct_handoff(self):
        reply = {"question": "İade işlemi için sadece beklemeli miyim?",
                 "answer_tr": "Beklemek gerekir.", "review": {"approved": True},
                 "handoff_required": True, "source_ids": ["ORDER:DEMO-3102"],
                 "evidence": {}, "trace": []}
        result = check_return_reply(reply, self.cases["P02"]["order"])
        self.assertTrue(result["handoff_required"])
        self.assertIn("başarısız", result["answer_tr"])
        self.assertNotIn("bekle", result["answer_tr"].lower())

    def test_live_phase_is_scoped_to_run_and_cleared_after_completion(self):
        with self.server() as origin, patch("run_presentation.local_available", return_value=True):
            def phase(token):
                with urlopen(origin + "/api/phase?run=" + token) as response:
                    return json.load(response)
            def model(case, question, memory, progress):
                progress["phase"] = "knowledge"
                self.assertEqual(phase("active"), {"phase": "knowledge"})
                progress["events"] = [{"status": "feedback", "target": "knowledge", "message": "Sorguyu düzelt."},
                                      {"status": "started", "role": "knowledge"}]
                self.assertEqual(phase("active")["feedback"], "Sorguyu düzelt.")
                self.assertEqual(phase("other"), {"phase": None})
                return {"ok": True}
            request = Request(origin + "/api/run",
                data=json.dumps({"run":"active", "question":"Param yattı mı?", "case":"P01", "memory":True}).encode(),
                headers={"Content-Type":"application/json", "Origin":origin})
            with patch("run_presentation.run_local", side_effect=model), urlopen(request) as reply:
                self.assertTrue(json.load(reply)["ok"])
            self.assertEqual(phase("active"), {"phase": None})

    def test_live_draft_prompt_matches_the_actual_call(self):
        from run_presentation import local_model
        progress, prompts = {}, {}
        with patch("run_presentation.ask_json") as send:
            local_model("Kaynaklara dayan.", "{}", {}, label="coordinator_draft",
                        prompts=prompts, progress=progress)
            self.assertEqual(progress["phase"], "coordinator_draft")
            self.assertIn("iki kısa", prompts["system"])
            self.assertEqual((prompts["system"], prompts["user"]), send.call_args.args[:2])

    def test_unsupported_inline_citation_does_not_reach_customer(self):
        reply = {"question": "Param yattı mı?", "answer_tr": "Ödeme bekliyor. [SHIP-01]",
                 "review": {"approved": True}, "handoff_required": False,
                 "source_ids": ["ORDER:DEMO-3101"], "evidence": {}, "trace": []}
        checked = check_return_reply(reply, self.cases["P01"]["order"])
        self.assertTrue(checked["record_guard"])
        self.assertTrue(checked["trace"][-1]["bad_source"])
        self.assertNotIn("SHIP-01", checked["answer_tr"])

    def test_correct_reference_and_approval_cannot_override_status(self):
        for key, question, false_claim in [
            ("P01", "Hesabıma geçti mi?", "Ödemeniz tamamlandı."),
            ("P03", "Param yattı mı?", "DEMO-REF-3103 işleminiz başarısız oldu."),
            ("P05", "İadem reddedildi mi?", "İadeniz kesin reddedildi."),
        ]:
            order = self.cases[key]["order"]
            source = "ORDER:" + order["order_id"]
            reply = {"question": question, "answer_tr": false_claim, "review": {"approved": True},
                     "handoff_required": key == "P05", "source_ids": [source], "trace": [],
                     "evidence": {source: order}}
            checked = check_return_reply(reply, order)
            self.assertNotEqual(checked["answer_tr"], false_claim)
            self.assertTrue(checked["record_guard"])
            self.assertTrue(checked["trace"][-1]["verified_text"])

    def test_inbox_replays_validated_records_without_model_or_external_actions(self):
        with self.server() as origin, patch("run_presentation.run_local") as run:
            with urlopen(origin + "/api/inbox") as response:
                rows = json.load(response)
            self.assertEqual([r["id"] for r in rows if r["handoff"]], ["P02", "P04", "P05", "P06"])
            self.assertEqual(len(rows), 6)
            self.assertEqual([rows[3]["decision"], rows[5]["decision"]], ["missing", "conflict"])
            for row in rows:
                self.assertEqual(row["question"], self.cases[row["id"]]["question"])
            run.assert_not_called()

    def test_inbox_rejects_wrong_order_or_message(self):
        from run_presentation import inbox, ROOT, read_json
        first = read_json(ROOT / "artifacts/short-prompts-2026-12-18/P01.json")
        for change in ({"question": "Başka talep"}, {"answer": "Tamamlandı"}, {"sources": []},
                       {"order_id": "DEMO-3106"}, {"handoff": True}):
            with patch("run_presentation.read_json", return_value={**first, **change}):
                with self.assertRaises(ValueError):
                    inbox({"P01": self.cases["P01"]})

    def quick(self, origin, key, text):
        payload = {"case": key, "question": text, "memory": True, "run": "current"}
        req = Request(origin + "/api/quick", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "Origin": origin})
        with urlopen(req) as response:
            return json.load(response)

    def test_status_without_model_when_busy_matches_all_six_final_rules(self):
        from run_presentation import MODEL_LOCK, inbox
        with self.server() as origin, MODEL_LOCK, patch("run_presentation.local_available") as available, \
             patch("run_presentation.run_local") as model:
            for row in inbox(self.cases):
                status = self.quick(origin, row["id"], row["question"])
                self.assertEqual(status["run"], "current")
                for name in ("order_id", "answer", "handoff"):
                    self.assertEqual(status[name], row[name])
            available.assert_not_called()
            model.assert_not_called()

    def test_quick_lookup_rejects_cross_order_and_unrelated_questions(self):
        with self.server() as origin:
            self.assertIsNone(self.quick(origin, "P01", "Kargo nerede?"))
            for text in ("DEMO-3106 para iadem", "DEMO-REF-3103 ödeme", " "):
                with self.assertRaises(HTTPError) as error:
                    self.quick(origin, "P01", text)
                self.assertEqual(error.exception.code, 400)


class ReplayTests(unittest.TestCase):
    def test_six_saved_cases_reproduce_the_full_demo(self):
        """Replay the LLM only. Exercise the real API, MCP, RAG and refund checks."""
        from run_presentation import ROOT, read_json, run_local
        for key, case in load_archive()[0].items():
            row = read_json(ROOT / "artifacts" / "short-prompts-2026-12-18" / (key + ".json"))
            decisions = [(s["result"], {}) for s in row["trace"] if s["operation"] == "model_decision"]
            with self.subTest(case=key), patch("run_presentation.ask_json", side_effect=decisions):
                actual = run_local(case, case["question"], row["mode"] == "memory_on")
                self.assertNotIn("feedback", [e["status"] for e in actual["events"]])
                if key in ("P04", "P06"):
                    self.assertEqual(actual["events"][-1]["status"], "blocked")
                # The old recordings predate both guard flags. Verify them separately.
                guard = actual["trace"][-1]
                self.assertTrue(guard.pop("verified_text"))
                self.assertEqual(guard.pop("bad_source"), key in {"P02", "P03"})
                # Recompute policy evidence for the saved query. Only that part of the
                # old run may change, including the IDs shared with the coordinator.
                if actual["draft_prompt"]:
                    from supportlab.rag import retrieve
                    query = next(x["arguments"]["query"] for x in row["trace"]
                                 if x.get("tool") == "search_policy")
                    docs = retrieve(query)
                    self.assertEqual(docs[0]["id"], "RET-02")
                    self.assertTrue(all(d["retrieval"] == "semantic" for d in docs))
                    order = row["sources"][0]
                    row["sources"] = [order] + [{"id":d["id"], "value":d, "cited":False} for d in docs]
                    ids = [source["id"] for source in row["sources"]]
                    for step in row["trace"]:
                        if step["role"] == "knowledge" and step["operation"] == "share_evidence":
                            step["source_ids"] = ids
                    prompt = json.loads(row["draft_prompt"]["user"])
                    prompt["evidence"] = {order["id"]: prompt["evidence"][order["id"]],
                                          **{d["id"]: d for d in docs}}
                    row["draft_prompt"]["user"] = json.dumps(prompt, ensure_ascii=False)
                for field in ("answer", "handoff", "trace", "sources", "memory", "draft_prompt", "model_calls"):
                    self.assertEqual(actual[field], row[field], field)
