import contextlib
import io
import unittest
from scripts import inspect_evidence as demo

class EvidenceTests(unittest.TestCase):
    def test_presented_retrieval(self):
        cases = demo.load_archive()[0]
        for name in ("P01", "P06", "P04"):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                docs, handoff = demo.inspect(cases[name], "iade ürün kontrolü ödeme politikası", direct=True)
            self.assertEqual(len(docs), 3)
            self.assertTrue(all(d["retrieval"] == "semantic" for d in docs))
            self.assertEqual(docs, sorted(docs, key=lambda d: -d["cosine"]))
            self.assertEqual(docs[0]["id"], "RET-02")
            self.assertEqual(handoff, cases[name]["reference"]["handoff_required"])
            self.assertEqual("FB-001" in out.getvalue(), name=="P01")
            if name=="P01":
                self.assertIn("eski örnek kullanılır mı? False", out.getvalue())
