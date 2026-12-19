import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from supportlab import rag, vectors

class SearchTests(unittest.TestCase):
    def test_real_vec0_index_reuses_documents_and_detects_stale_text(self):
        docs = [{"id": key, "title": key, "text":"test", "hint":""} for key in ["X","Y"]]
        a = [1.0,0.0]+[0.]*(vectors.DIM-2)
        b = [0.0,1.0]+[0.]*(vectors.DIM-2)
        with TemporaryDirectory() as folder, patch.object(vectors, "embed", side_effect=[[a,b],[b]]) as emb:
            path = Path(folder)/"test.sqlite3"
            vectors.build(docs, path)
            self.assertEqual(vectors.search("Başka kelimeler",docs,path), {"X":0.0,"Y":1.0})
            docs[0]["text"] = "yeni"
            with self.assertRaises(ValueError):
                vectors.search("Soru",docs,path)
            self.assertEqual(emb.call_count,2)

    def test_semantic_match_without_keyword_is_evidence(self):
        scores = {p["id"]: 0.12 for p in rag.documents()}
        scores["RET-04"] = 0.69
        with patch.object(vectors,"search",return_value=scores):
            r = rag.semantic_search("Masanın ayağı çatlamış")
            self.assertNotIn("keyword", r)
            self.assertEqual(r["sources"][0]["id"],"RET-04")
            self.assertNotIn("hint",r["sources"][0])
            self.assertEqual(len(r["sources"]),1)

    def test_only_cosine_can_admit_or_reorder_a_document(self):
        docs = rag.documents()
        scores = {d["id"]:0.10 for d in docs}
        scores.update({"RET-02":0.49999, "SHIP-01":0.65, "REF-01":0.64, "OPS-02":0.50})
        with patch.object(vectors, "search", return_value=scores), patch.object(rag, "words") as words:
            found = rag.retrieve("İade ürün kontrolü ve ücret iadesi")
            self.assertEqual([d["id"] for d in found], ["SHIP-01", "REF-01", "OPS-02"])
            self.assertTrue(all("match_score" not in d for d in found))
            words.assert_not_called()

    def test_unavailable_embeddings_never_return_lexical_results(self):
        with patch.object(vectors,"search",side_effect=TimeoutError()):
            r = rag.semantic_search("Ürün kontrolü ve ücret iadesi")
            self.assertEqual(r["mode"], "unavailable")
            self.assertEqual(r["sources"], [])
            with self.assertRaises(rag.SearchUnavailable):
                rag.retrieve("İade ödemesi")

    def test_query_rejected_on_invalid_vector(self):
        with patch.object(vectors, "urlopen"), patch.object(vectors.json,"load",return_value={"embeddings":[[1,2]]}):
            with self.assertRaises(ValueError):
                vectors.embed(["test"])

    def test_no_model_for_empty_or_unsupported_question(self):
        with patch.object(vectors,"search") as search:
            for q in ("", "Garanti kaç yıl?"):
                self.assertFalse(rag.semantic_search(q)["sources"])
            search.assert_not_called()
