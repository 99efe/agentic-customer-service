from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen
import json
import unittest

from supportlab.api import DATA, demo_api, load_orders
from supportlab.workflow import fetch_order, load_policies, run_case

ROOT = Path(__file__).resolve().parents[1]


class SupportWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = demo_api()
        cls.url = cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None, None, None)

    def test_prepared_business_and_boundary_contracts_over_real_http(self):
        scenarios = json.loads((ROOT/'evaluation/scenarios.json').read_text())['scenarios']
        for case in scenarios:
            with self.subTest(case=case['id']):
                actual = run_case(case['message'], case['order_id'], self.url, case['as_of'])
                for key in ['decision','handoff_required','action_taken']:
                    self.assertEqual(actual[key], case['expected'][key])
                self.assertEqual([r['policy_id'] for r in actual['references']], case['expected']['policy_ids'])

    def test_delayed_order_does_not_start_post_delivery_return_clock(self):
        result = run_case('Siparişim gecikti; iade veya iptal olur mu?', 'DEMO-1001', self.url)
        self.assertIn('3 gün', result['answer_tr'])
        self.assertIn('iade süresi bu sipariş için başlamadı', result['answer_tr'])
        self.assertIn('onaylanmış değildir', result['answer_tr'])
        self.assertTrue(result['handoff_required'])
        self.assertEqual(result['action_taken'], 'none')

    def test_not_late_order_is_not_reported_as_late(self):
        result = run_case('Siparişim gecikti mi?', 'DEMO-1009', self.url)
        self.assertIn('henüz geçmemiş', result['answer_tr'])
        self.assertNotIn('3 gün', result['answer_tr'])

    def test_no_identifier_means_no_api_call(self):
        with patch('supportlab.workflow.fetch_order') as tool:
            result = run_case('Siparişimi iade etmek istiyorum.', None, self.url)
        tool.assert_not_called()
        self.assertEqual(result['decision'], 'need_order_id')

    def test_invalid_identifier_means_no_api_call(self):
        with patch('supportlab.workflow.fetch_order') as tool:
            result = run_case('Siparişimi iade etmek istiyorum.', '../orders', self.url)
        tool.assert_not_called()
        self.assertEqual(result['decision'], 'invalid_order_id')

    def test_unavailable_api_escalates_without_invented_order(self):
        with patch('supportlab.workflow.fetch_order', side_effect=RuntimeError('unavailable')):
            result = run_case('Siparişimi iade etmek istiyorum.', 'DEMO-1001', self.url)
        self.assertEqual(result['decision'], 'api_unavailable')
        self.assertTrue(result['handoff_required'])

    def test_unknown_question_is_not_answered_with_unrelated_policy(self):
        with patch('supportlab.workflow.fetch_order') as tool:
            result = run_case('Garanti hangi arızaları karşılıyor?', 'DEMO-1002', self.url)
        tool.assert_not_called()
        self.assertEqual(result['decision'], 'unsupported_question')
        self.assertNotIn('RET-01', [r['policy_id'] for r in result['references']])

    def test_cancelled_order_is_not_proof_of_refund(self):
        result = run_case('Siparişimin ücret iadesi yapıldı mı?', 'DEMO-1007', self.url)
        self.assertEqual(result['decision'], 'refund_status_requires_review')
        self.assertTrue(result['handoff_required'])
        self.assertIn('yapıldığını söyleyemeyiz', result['answer_tr'])

    def test_role_trace_reports_baseline_implementation_truthfully(self):
        result = run_case('Siparişimi iade etmek istiyorum.', 'DEMO-1002', self.url)
        self.assertEqual(result['mode'], 'deterministic_baseline')
        self.assertEqual([x['role'] for x in result['trace']], ['coordinator','operations','knowledge','reviewer'])
        self.assertFalse(result['trace'][1]['mcp_used'])
        self.assertFalse(result['trace'][2]['rag_used'])

    def test_cited_documents_match_the_actual_policy_text(self):
        for policy in load_policies().values():
            document = (ROOT / policy['document']).read_text()
            self.assertIn(policy['policy_id'], document)
            self.assertIn(policy['text'], document)

    def test_business_records_are_not_mutated(self):
        before = load_orders()
        run_case('Siparişimi iptal etmek istiyorum.', 'DEMO-1003', self.url)
        after = fetch_order(self.url, 'DEMO-1003')
        self.assertEqual(after, before['DEMO-1003'])

    def test_order_identity_mismatch_requires_review(self):
        bad = dict(load_orders()['DEMO-1002'], order_id='DEMO-1001')
        with patch('supportlab.workflow.fetch_order', return_value=bad):
            result = run_case('Siparişimi iade etmek istiyorum.', 'DEMO-1002', self.url)
        self.assertEqual(result['decision'], 'conflicting_order_data')
        self.assertTrue(result['handoff_required'])

    def test_local_rest_api_contract(self):
        with urlopen(self.url+'/health') as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.load(response)['data_mode'], 'fictional_demo')
        with self.assertRaises(HTTPError) as missing:
            urlopen(self.url+'/orders/DEMO-9999')
        self.assertEqual(missing.exception.code, 404)
        with self.assertRaises(HTTPError) as malformed:
            urlopen(self.url+'/orders/not-a-demo-order')
        self.assertEqual(malformed.exception.code, 400)

    def test_non_loopback_configuration_is_refused(self):
        with self.assertRaises(ValueError):
            fetch_order('http://example.com', 'DEMO-1001')

    def test_test_answers_are_outside_the_runtime_data_directory(self):
        for file in DATA.rglob('*'):
            if file.is_file():
                self.assertNotIn(b'"expected"', file.read_bytes())


if __name__ == '__main__':
    unittest.main()
