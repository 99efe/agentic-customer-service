"""Run using the demo policies, without an Ollama connection."""
from unittest import TestCase
from unittest.mock import patch
import json

from run_presentation import load_archive
from supportlab import chat_rag, customer
from supportlab.rag import documents


class ChatRagTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orders = customer.fixtures(load_archive()[0])
        cls.docs = {d['id']: d for d in documents()}

    def query(self, code='3101', ids=('REF-01', 'RET-02'), topic='refund', reply=None):
        hits = {'mode':'semantic','sources':[self.docs[k] for k in ids]}
        def generate(prompt, body, schema, **options):
            return {'explanation':schema['properties']['explanation']['enum'][0]}, {}
        with patch.object(customer,'classify',return_value=topic), \
             patch.object(chat_rag,'semantic_search',return_value=hits), \
             patch.object(chat_rag,'ask_json',side_effect=reply or generate) as self.model:
            return customer.chat('İadem ne durumda?', code, self.orders)

    def test_actual_prompt_uses_selected_passages_and_verified_status(self):
        row = self.query(ids=('RET-02','REF-01','PAY-01'))
        args, opts = self.model.call_args
        self.assertEqual((opts['model'],opts['port']), ('qwen3:4b',11435))
        self.assertEqual(row['rag']['prompt'], {'system':args[0], 'user':args[1]})
        ctx = json.loads(args[1])
        self.assertEqual(set(ctx['documents']), {'RET-02','REF-01'})
        self.assertEqual(ctx['verified'], row['verified'])
        self.assertIn('bekliyor', ctx['verified'])
        self.assertNotIn('geri gelmesi beklenir', args[1])
        self.assertIn(row['rag']['explanation'], row['answer'])
        self.assertIn(row['rag']['explanation'], self.docs[row['rag']['source']]['text'])

    def test_changing_retrieved_evidence_changes_explanation_only(self):
        a,b = self.query(ids=('RET-02',)), self.query(ids=('REF-01',))
        self.assertNotEqual(a['answer'], b['answer'])
        self.assertEqual(a['verified'], b['verified'])

    def test_spurious_payment_claim_never_reaches_customer(self):
        row = self.query(reply=lambda *a,**k: ({'explanation':'Ödemeniz yapıldı!'},{}))
        self.assertEqual(row['rag']['status'],'rejected')
        self.assertEqual(row['answer'],row['verified'])

    def test_wrong_topic_or_no_sources_skips_generation(self):
        for ids in [(), ('SHIP-01',)]:
            row = self.query(ids=ids)
            self.model.assert_not_called()
            self.assertEqual(row['rag']['status'],'no_source')

    def test_timeout_preserves_status(self):
        row = self.query(reply=TimeoutError())
        self.assertEqual(row['answer'],row['verified'])
        self.assertEqual(row['rag']['status'],'unavailable')

    def test_changed_policy_cannot_silently_reuse_sentence_positions(self):
        with patch.dict(self.docs['RET-02'],text='A. B. Ödeme tamamlandı.'):
            row = self.query(ids=('RET-02',))
            self.model.assert_not_called()
            self.assertEqual(row['answer'],row['verified'])

    def test_all_six_refund_decisions_remain_intact(self):
        for code in range(3101,3107):
            row=self.query(str(code),ids=('RET-02','REF-01','REF-03'))
            self.assertEqual(row['rag']['status'],'grounded')
            self.assertEqual(row['verified'],customer.respond(self.orders['DEMO-'+str(code)],'refund'))
            self.assertTrue(row['answer'].startswith(row['verified']+'\n\n'))

    def test_no_purchase_confirmation_from_document(self):
        row=self.query('1003', ('PAY-01',), 'purchase')
        self.assertIn('doğrulanmadı',row['answer'])
        self.assertEqual(row['rag']['source'],'PAY-01')
