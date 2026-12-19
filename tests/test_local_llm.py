from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from supportlab.local_llm import ask_json

SCHEMA = {"properties": {"source_ids": {"items": {"enum": ["SHIP-01"]}}}}


class LocalModelTests(unittest.TestCase):
    reply = {"answer_tr": "İnceleme gerekli [SHIP-01].", "source_ids": ["SHIP-01"], "handoff_required": True}

    def response(self, **updates):
        data = {"done": True, "done_reason": "stop", "message": {"content": json.dumps(self.reply)},
                "prompt_eval_count": 20, "eval_count": 30, "total_duration": 2_000_000_000}
        data.update(updates)
        return BytesIO(json.dumps(data).encode())

    def test_request_stays_local_without_credentials_and_uses_actual_context(self):
        with patch.dict("os.environ", {}, clear=True), patch("supportlab.local_llm.urlopen", return_value=self.response()) as send:
            reply, meta = ask_json("rules", "actual order and sources", SCHEMA)
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
        self.assertNotIn("Authorization", request.headers)
        self.assertEqual(payload["messages"][1]["content"], "actual order and sources")
        self.assertEqual(payload["format"]["properties"]["source_ids"]["items"]["enum"], ["SHIP-01"])
        self.assertEqual(reply, self.reply)
        self.assertEqual(meta["provider"], "ollama_local")
        self.assertEqual(meta["total_seconds"], 2)

    def test_truncated_or_malformed_output_is_not_accepted(self):
        for changes in [{"done": False}, {"done_reason": "length"}, {"message": {}},
                        {"message": {"content": "not json"}}]:
            with self.subTest(changes=changes), patch("supportlab.local_llm.urlopen", return_value=self.response(**changes)):
                with self.assertRaises(RuntimeError):
                    ask_json("rules", "context", SCHEMA)

    def test_connection_errors_do_not_retry_or_fall_back_to_cloud(self):
        for error in [URLError("offline"), HTTPError("http://127.0.0.1:11434/api/chat", 404, "raw detail", {}, None)]:
            with self.subTest(error=error), patch("supportlab.local_llm.urlopen", side_effect=error) as send:
                with self.assertRaises(RuntimeError):
                    ask_json("rules", "context", SCHEMA)
                self.assertEqual(send.call_count, 1)
