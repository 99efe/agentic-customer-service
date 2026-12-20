"""Regression cases from the live Turkish chat. The model doubles are intentionally fallible."""
from unittest import TestCase
from unittest.mock import patch
from run_presentation import load_archive
from supportlab import chat_rag, customer, order_codes, rag


class ChatSafety(TestCase):
    orders = customer.fixtures(load_archive()[0])
    docs = {row['id']: row for row in rag.documents()}

    def test_amounts_dates_and_card_suffixes_do_not_select_an_order(self):
        for value in ('1002 TL', '1002,50 ₺', '₺1002', '1.002,50 TL', '1002 lira',
                      '1002 TRY', '2026 yılında', '04.11.2026 tarihinde', '2026-11-04',
                      'kartımın son dört hanesi 1002', 'takip numarası 1002'):
            with self.subTest(value=value):
                for selected in ('3101', ''):
                    code, _, error = order_codes.resolve(value+' ödedim, siparişim nerede?', selected, customer.PRODUCTS)
                    self.assertEqual((code,error), (selected,''))
        self.assertEqual(order_codes.resolve('1002 TL ödedim #3101 kargom nerede?', '', customer.PRODUCTS)[0], '3101')

    def test_context_is_preserved_through_order_lookup(self):
        with patch.object(customer, 'ask_json', return_value=({'topic':'refund'},{})), \
             patch.object(customer, 'explain', return_value=({}, {'status':'no_source'})):
            row = customer.chat('1002 TL ödedim, siparişim nerede?', '3101', self.orders)
            self.assertEqual(row['record']['order_id'], 'DEMO-3101')
            self.assertIn('teslim', customer.public_reply(row)['answer'])

    def test_unmarked_conflict_does_not_query_either_record(self):
        with patch.object(customer,'fetch_order') as read:
            result = customer.chat('Referansım 1002 kargom nerede?', '3101', self.orders)
            self.assertNotIn('record', result)
            self.assertEqual(result['code'],'3101')
            self.assertIn('seçin',result['answer'])
            read.assert_not_called()

    def test_negated_intent_beats_wrong_classifier(self):
        with patch.object(customer,'ask_json',return_value=({'topic':'refund'},{})):
            for msg in ('İade istemiyorum, kargom nerede?', 'İade etmek istemiyorum. Siparişim nerede?',
                        'İADE DEĞİL, paketim nerede?', 'İade falan istemiyorum, paketimin yerini söyler misiniz?',
                        'İki kez sordum, kargom nerede?', 'Ödemeyi sormuyorum, teslimat tarihi ne?'):
                self.assertEqual(customer.classify(msg),'shipment',msg)
            self.assertEqual(customer.classify('İade değil, ödemem size ulaştı mı?'),'purchase')
            self.assertEqual(customer.classify('İade istemiyorum'),'unclear')
            self.assertEqual(customer.classify('Kargoyu değil, iademi soruyorum'),'refund')
            self.assertEqual(customer.classify('Teslim edildi görünüyor ama almadım'),'missing')

    def test_disputes_and_action_requests_never_confirm_payment(self):
        with patch.object(customer,'fetch_order') as read:
            for msg in ('Benden izinsiz para çekildi', 'Ürünü satın almadım, para çekildi.',
                        'Para iadesi yapın.', 'Ücreti geri yatırın.', 'Ödeme yapmadım.'):
                reply = customer.public_reply(customer.chat(msg,'3101',self.orders))
                self.assertTrue(reply['offer'])
                self.assertNotRegex(reply['answer'],'alındı|onaylandı|tamamlandı')
            read.assert_not_called()

    def test_sensitive_input_stays_out_of_models_and_offers(self):
        with patch.object(customer,'classify') as classify:
            for message in ('Kartımın arkasındaki üç rakamı yazayım mı?', 'CVV 000', '0000 0000 0000 0000'):
                reply = customer.public_reply(customer.chat(message,'3101', self.orders))
                self.assertNotIn('offer',reply)
                self.assertIn('paylaşmayın',reply['answer'])
            classify.assert_not_called()

    def policy(self, question, sources, selected='3101', wrong=False):
        def model(prompt, context, schema, **kw):
            quote = 'İade işlemi tamamlandı.' if wrong else schema['properties']['explanation']['enum'][0]
            return {'explanation':quote}, {}
        with patch.object(chat_rag, 'semantic_search',return_value={'mode':'semantic','sources':sources}), \
             patch.object(chat_rag,'ask_json',side_effect=model), patch.object(customer,'fetch_order') as read:
            row = customer.chat(question, selected, self.orders)
            read.assert_not_called()
            self.assertNotIn('record',row)
            return row, customer.public_reply(row)

    def test_duplicate_review_requires_verified_evidence(self):
        for q in ('Kartımdan iki kez para çekildi. Fazla ödeme aldınız mı?', 'Aynı meblağ benden iki kere alınmış.',
                  'Karttan 2 defa kesildi', 'Ekstremde aynı işlem iki tane görünüyor.', 'Kartımdan iki çekim yapılmış'):
            raw, public = self.policy(q,[self.docs['PAY-01'],self.docs['PAY-02']])
            self.assertEqual(raw['rag']['source'],'PAY-02')
            self.assertIn('karşılaştır',public['answer'])
            self.assertNotRegex(public['answer'],'alındı|onaylandı|tamamlandı|iletildi|PAY-02')
            self.assertTrue(public['offer'])

    def test_window_comes_from_verified_document_even_without_order(self):
        for code in ('','1001','1003','3101'):
            for q in ('Ürünü kaç gün içinde iade edebilirim?', 'iade icin kac gunum var', 'İade süresi nedir?'):
                raw, public = self.policy(q,[self.docs['RET-01']],code)
                self.assertEqual(raw['rag']['source'],'RET-01')
                self.assertIn('14 gün',raw['rag']['explanation'])
                self.assertIn('14 gün',public['answer'])
                self.assertNotIn('offer',public)
                self.assertNotRegex(public['answer'],'bekliyor|RET-01|kayıt')

    def test_policy_cannot_invent_deadlines_or_approve_a_charge(self):
        for docs,wrong in [([],False),([self.docs['RET-02']],False),([self.docs['RET-01']],True),
                           ([dict(self.docs['RET-01'],text='30 gün.')],False)]:
            _, public = self.policy('İade için kaç günüm var?',docs,wrong=wrong)
            self.assertNotRegex(public['answer'],'gün|tamamlandı|onaylandı')
            self.assertTrue(public['offer'])
        _, public = self.policy('Kartımdan iki kere çekildi', [self.docs['PAY-01']])
        self.assertIn('doğrulayamıyorum', public['answer'])
        self.assertNotIn('karşılaştır',public['answer'])
        self.assertTrue(public['offer'])

    def test_damaged_product_and_opened_product_are_not_refund_status(self):
        for msg, expected, wording in [('Ürün kırık geldi, iade etmek istiyorum.', 'RET-04', 'hasarlı'),
                                       ('Kutuyu açtım, iade edebilir miyim?', 'RET-01','engel olmaz'),
                                       ('İade için 14 günü geçirdim', 'RET-01','reddedilmez'),
                                       ('Teslimat adresimi değiştirebilir miyim?', 'SHIP-03','Adresiniz henüz')]:
            _, public = self.policy(msg,[self.docs[expected]])
            self.assertIn(wording,public['answer'])
            self.assertNotIn('onaylandı',public['answer'])

    def test_bank_delay_is_distinct_from_product_return_window(self):
        with patch.object(customer,'ask_json',return_value=({'topic':'window'},{})):
            self.assertEqual(customer.classify('İade param kaç günde hesabıma yatar?'),'refund')
            self.assertEqual(customer.classify('Para iadesi kaç günde hesabıma geçer?'),'refund_time')
            self.assertEqual(customer.classify('İade sürecimi öğrenebilir miyim?'),'refund')

    def test_wrong_guess_on_hold_or_delivery(self):
        with patch.object(customer, 'ask_json',return_value=({'topic':'hold'},{})):
            self.assertEqual(customer.classify('Kartımdan düştü, size geçti mi?'),'purchase')
            self.assertEqual(customer.classify('Kartımdan çekildi ama sipariş gelmedi'),'both')
            self.assertEqual(customer.classify('Provizyonda gözüküyor.'),'hold')
            self.assertEqual(customer.classify('Paramı aldınız, siparişim hâlâ yok.'),'both')
        for topic in ('both','shipment'):
            self.assertNotIn('SHIP-04',chat_rag.scope(self.orders['DEMO-3101'],topic)[1])

    def test_staff_refund_preview_excludes_unrelated_requests(self):
        for msg in ('İade istemiyorum, kargom nerede?', 'Kartımdan iki kez çekildi', 'İade süresi kaç gün?',
                    '1002 TL ödedim, siparişim nerede?', 'Ödemem size ulaştı mı?'):
            self.assertFalse(rag.payment_question(msg),msg)
        self.assertTrue(rag.payment_question('Param yattı mı?'))

    def test_charge_concerns_override_an_incorrect_purchase_prediction(self):
        with patch.object(customer,'ask_json',return_value=({'topic':'purchase'},{})):
            for msg in ('Kartımdan çift çekilmiş.', 'Kartımdan aynı tutar bir daha çekilmiş.'):
                self.assertEqual(customer.classify(msg),'duplicate')
            self.assertEqual(customer.classify('Alışverişim yok, para çekilmiş.'),'dispute')
            self.assertEqual(customer.classify('1002 TL yerine 1200 TL çekildi.'),'amount')
            self.assertEqual(customer.classify('İki kere ödeme yapmadım, iademi soruyorum.'),'refund')

    def test_declined_actions_do_not_override_shipping(self):
        with patch.object(customer,'ask_json',return_value=({'topic':'refund'},{})):
            for msg in ('İade talep etmiyorum. Kargomu kontrol eder misiniz?', 'İade yapmadım, kargom nerede?',
                        'İade talebim yok, ürün ne zaman teslim edilecek?', 'Temsilciye bağlama, ürünüm nerede?'):
                self.assertEqual(customer.classify(msg),'shipment',msg)

    def test_no_tracking_number_means_no_advice_to_use_one(self):
        row = dict(code='3101', record=self.orders['DEMO-3101'], answer='Takip numarası görünmüyor.',
                   rag=dict(status='grounded',source='SHIP-04',explanation='Paketin nerede olduğunu...'))
        self.assertEqual(customer.public_reply(row)['answer'], row['answer'])
