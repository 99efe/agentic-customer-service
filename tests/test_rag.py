from pathlib import Path
from unittest.mock import patch
import json
import unittest

from supportlab.api import demo_api
from supportlab.rag import words, retrieve, prepare, check_answer


class RetrievalTests(unittest.TestCase):
    def test_turkish_capital_letters_and_common_suffixes(self):
        self.assertIn('iade', words('İADE İŞLEMİ VE SİPARİŞİM'))
        self.assertIn('siparis', words('İADE İŞLEMİ VE SİPARİŞİM'))

    def test_return_policy_is_found_by_content_not_a_preselected_rule(self):
        self.assertEqual(retrieve('İade talep edebilir miyim?')[0]['id'], 'RET-01')
        self.assertEqual(retrieve('Can I return this order?')[0]['id'], 'RET-01')

    def test_shipping_policy_is_in_retrieved_passages_for_main_question(self):
        found = retrieve('Siparişim gecikti, ürün henüz teslim edilmedi; iptal veya iade olur mu?')
        self.assertIn('SHIP-01', [p['id'] for p in found])

    def test_unknown_topic_returns_no_document(self):
        self.assertEqual(retrieve('Garanti hangi arızaları karşılıyor?'), [])

    def test_passages_come_from_the_policy_files(self):
        root = Path(__file__).resolve().parents[1]
        for item in retrieve('Kargo teslim ve iade'):
            text = (root/'data/policies'/f"{item['id']}.txt").read_text()
            self.assertIn(item['text'], text)
            self.assertGreaterEqual(item['cosine'], 0.50)
            self.assertNotIn('match_score', item)

    def test_empty_query_does_not_select_arbitrary_documents(self):
        self.assertEqual(retrieve(''), [])

    def test_answer_with_unknown_source_is_rejected(self):
        context = {'sources': [{'id':'SHIP-01'}]}
        with self.assertRaises(RuntimeError):
            check_answer({'answer_tr':'Bir yanıt', 'source_ids':['MADE-UP-01'], 'handoff_required':False}, context)

    def test_missing_sources_or_wrong_field_types_are_rejected(self):
        for reply in [None, {}, {'answer_tr':'Yanıt', 'source_ids':[], 'handoff_required':True},
                      {'answer_tr':'Yanıt', 'source_ids':['SHIP-01'], 'handoff_required':'false'}]:
            with self.subTest(reply=reply), self.assertRaises(RuntimeError):
                check_answer(reply, {'sources':[{'id':'SHIP-01'}]})


class RagInputIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = demo_api()
        cls.url = cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_context_uses_actual_order_and_does_not_include_answer_keys(self):
        result = prepare('Siparişim gecikti; iade olur mu?', 'DEMO-1001', self.url)
        self.assertEqual(result['order']['status'], 'in_transit')
        self.assertEqual(result['order']['days_past_promised_delivery'], 3)
        self.assertIsNone(result['order']['days_since_delivery'])
        raw = json.dumps(result)
        self.assertNotIn('fixture_kind', raw)
        self.assertNotIn('expected', raw)
        self.assertNotIn('answer_tr', raw)

    def test_conflicting_order_is_not_passed_to_model(self):
        with self.assertRaisesRegex(RuntimeError, 'çelişkili'):
            prepare('Siparişimi iade etmek istiyorum.', 'DEMO-1008', self.url)

    def test_no_policy_does_not_trigger_order_or_model_call(self):
        with patch('supportlab.rag.fetch_order') as tool, self.assertRaises(RuntimeError):
            prepare('Garanti hangi arızaları karşılıyor?', 'DEMO-1002', self.url)
        tool.assert_not_called()
