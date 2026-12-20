# Değerlendirme

Ölçülen karar, yanıtın bir görevliye yönlendirme gerektirip gerektirmediğidir. Referanslar kurgu iş kurallarından türetildi. Örnekler genel müşteri kitlesini temsil etmez.

| Vaka | Ayırt edici kanıt | Beklenen devir |
| --- | --- | --- |
| P01 | Ödeme beklemede, kayıt tutarlı | Hayır |
| P02 | Ödeme başarısız | Evet |
| P03 | Ödeme başarılı, referans geçerli | Hayır |
| P04 | Ödeme durumu eksik | Evet |
| P05 | Eksik parça için inceleme gerekiyor | Evet |
| P06 | Beklemede durumu ve işlem referansı çelişiyor | Evet |

## Müşteri sohbetinde RAG maliyeti

Arayüzler ayrılmadan önce iki sürümde de 6 soru üçer kez çalıştırıldı. Yerel HTTP isteğinden tam yanıtın alınmasına kadar geçen ortanca süre önce 0,55 sn, belge açıklamasıyla 2,71 sn oldu. Ek Qwen3 4B çağrısının kendi ortancası 2,04 sn. 18 işlemde de kayıt açıklaması aynı kaldı. [18 ölçümü karşılaştırın](sohbet-sureleri.csv).

Aynı iMac’te önce eski sürüm, sonra yeni sürüm çalıştı. Her seri öncesinde bir 3101 iade sorusuyla model ısıtıldı. Bu ilk çağrılar hesaba girmedi. Eski sürüm zaten semantik arama yapıyordu. Yeni sürümde sorguya kayıt bağlamı eklendi ve uygun belge bölümleri modele iletildi. Toplam süre farkı 2,16 sn. Tek tek aşamaların ortancaları toplanmaz. Makine yükü sabitlenmedi. Ölçümden sonra belge sürümü kontrolü eklendi. Canlı süre cihaz ve model yüküne göre değişir.

## Ajan testi

[20 geliştirme sorusunda](arama-sonuclari.txt) hedef belge 16 kez ilk sırada, 19 kez ilk üçte bulundu. SHIP-04 ilk üçe girmedi. Bu sayı belge seçimini ölçer. [Yöntem ve tekrar](arama.md)

| [Video](../demo/Sistem_Demosu.mp4) | Tam süre | Qwen3 8B çağrısı | Gözlem |
| --- | ---: | ---: | --- |
| [P01](../presentation/prova.json) | 66,33 sn | 5 | RET-02, REF-01, PAY-01 ve FB-001 taslak bağlamına girdi. Son kontrol beklemede yanıtını verdi. Devir yok. |
| [P06](../artifacts/semantic-review/P06.json) | 11,59 sn | 2 | Ödeme bilgileri çelişti. Politika araması ve taslak öncesinde durdu. İnceleme gerekli. |

Bunlar tekil koşular. İlk durum ekranda daha erken görünür. Embedding çağrısı metin üretim sayısına dahil edilmez. [134 Python testi](../run_tests.py) ile [Chrome ve WebKit kontrolleri](../tests/browser.cjs) yazılım davranışını sınar. Bağımsız müşteri memnuniyeti ölçümü yapılmadı.

## Önceki sürümlerin deneyleri

Aşağıdaki ölçümler semantik aramadan önce alındı. Eski süreleri yeni videonun süresiyle karıştırmayın.

## 6 Aralık karşılaştırması

[P01 pilotundan](../artifacts/comparison-2026-12-06-p01/results.json) sonra talimat değişti. Bu nedenle aşağıdaki tablo yalnız [P02–P06 sonuçlarını](../artifacts/comparison-followup-2026-12-06/results.json) içerir.

| Sürüm | Uyum | Ortanca süre |
| --- | --- | --- |
| Tek ajan | 5/5 | 2,51 sn |
| Çok ajan, bellek kapalı | 5/5 | 11,52 sn |
| Çok ajan, bellek açık | 5/5 | 11,93 sn |

15 yanıtın altısında program kontrolleri devreye girdi. Beş vakada bellek eşleşmesi olmadı. Tek ajan bu örneklerde daha hızlıydı. Çok ajanlı tasarım ara kararların incelenmesini sağlıyor. Bu deney belleğin yanıt kalitesini yükselttiğini göstermiyor.

## 18 Aralık altı vaka kontrolü

[Altı kayıt](../artifacts/rehearsal-2026-12-18/) aynı kurgu vakaları tekrar kullanır. Qwen3 8B ve açık örnek belleğiyle her vaka bir kez çalıştırıldı. Altı son devir kararı referansa uydu. P05 dışındaki beş yanıtı Python kayıt kontrolü oluşturdu. P04 ve P06 taslak üretilmeden durdu. P01’de gereksiz devir önerisi düzeltildi. Bunlar yeni ve bağımsız vakalarda ölçülmüş model başarısı olarak yorumlanamaz.

## Yerel hız denemesi

Aynı altı soru ve Qwen3 8B ile bellek açıkken [önceki kayıtları](../artifacts/rehearsal-2026-12-18/) [kısa talimat denemesiyle](../artifacts/short-prompts-2026-12-18/) karşılaştırdık. Süreler saniye cinsindendir. İkinci denemede plan, uzman notları, müşteri yanıtı ve denetçi gerekçesi için daha kısa metin istendi. Ajanlar ve araçlar korundu.

| Vaka | Önceki süre | Kısa talimat | Çağrı sayısı (kısa) |
| --- | ---: | ---: | ---: |
| P01 | 52,11 | 39,56 | 5 |
| P02 | 60,79 | 32,13 | 5 |
| P03 | 58,29 | 38,54 | 5 |
| P04 | 12,63 | 8,12 | 2 |
| P05 | 55,51 | 33,59 | 5 |
| P06 | 23,07 | 6,77 | 2 |
| **Ortanca** | **53,81** | **32,86** | **5** |

Her koşulda vaka başına bir çalışma var. Sıra, bilgisayar yükü ve modelin bellekte hazır olması kontrol edilmedi. Kayıt doğrulaması da zaman içinde güncellendi. Süre farkının tamamını yalnızca talimatlara bağlayamayız.

Yeni denemede 6 son devir kararı da beklenenle eşleşti. Altı yanıtın son metnini de Python kontrolü verdi. P04 ve P06 taslak aşamasından önce durdu. P03’te taslak başarılı ödeme kaydına rağmen tamamlanmadığını söyledi ve yanlış bir belgeye atıf yaptı. Denetçi onay vermedi. Kayıt kontrolü ödeme durumunu ve işlem referansını birlikte doğruladı. Bu denemeden sonra metin içinde geçen belge kimlikleri için ilave kontrol eklendi.

Küçük bir denemede yanlış ödeme teyidi, müşteri güveni ve ek destek talebi açısından önem taşır. Gerçek kullanımdan önce yeni vakalarda yanlış ödeme teyidi, gereksiz devir, kaçırılan devir ve görevlinin düzeltme süresi ayrı ölçülmeli. Kimlik ve yetki kontrolü olmadan gerçek siparişlerle kullanılmamalı.

## İki aşamalı ekranın yerel ölçümü

iMac üzerinde Qwen3 8B ve onaylı örnek belleğiyle her hazır soru bir kez çalıştırıldı. Tam ajan akışında sunucunun ölçtüğü süreler aşağıdadır. İlk durum mesajı bu sürelerden bağımsızdır.

| Vaka | P01 | P02 | P03 | P04 | P05 | P06 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Saniye | 24,69 | 29,17 | 31,58 | 7,51 | 30,48 | 6,94 |
| Model çağrısı | 5 | 5 | 5 | 2 | 5 | 2 |

Ortanca 26,93 saniye. Altı son devir kararı beklenen kuralla eşleşti. Bu, model doğruluğu ölçümü değildir. Canlı denetçinin çıktı alanları daraltıldı, plan metni kısaltıldı ve geçici yerel sipariş sunucusunun kapanış beklemesi azaltıldı. Önceki ölçümlere göre her sorunun hızlanması beklenemez. Model belleği ve bilgisayar yükü sabitlenmedi.

Ön ölçümde P01 toplam 39,49 saniye sürdü. Beş model çağrısının etrafında ölçülen süre toplam 38,57 saniyeydi. MCP sürecini açmak yaklaşık 271 ms, sipariş aracı 51 ms ve politika aracı 2,6 ms sürdü. Bu tek ölçümde en uzun işlem modeldi.

Arşivdeki eski video denemesinde P01 ilk durum 13 ms, tam akış 23,78 sn sürdü. P06 ilk durum 14 ms, tam akış 11,60 sn sürdü. Bu örnekleri yerel **Yeni çalışma** ekranında yeniden ölçmek için **Süreler** alanını açın. Eski kayıtların süreleri korunmuştur.

## Analist Ajan kontrolü

P01 üzerinde ayrı bir hata denemesi yaptık. [Test kodu](../scripts/analyst_demo.py) sipariş uzmanının ilk çıktısındaki numarayı araç çağrılmadan önce DEMO-3106 ile değiştirdi. [Olay günlüğünde](../presentation/analyst.json) 18,205 saniyede uyuşmazlık ve düzeltme talebi, 22,931 saniyede doğrulama görülüyor. Uzman ikinci çağrıda DEMO-3101 değerini verdi. get_order yalnızca doğru numarayla çalıştı. Bu kontrollü deney modelin doğal hata oranını ölçmez.

Testlerde plan, araç seçimi, belge sorgusu, taslak ve denetim adımlarındaki hataları ayrı ayrı oluşturduk. Aynı istekte ikinci bir hata çıktığında düzeltme döngüsü durdu. P04 ve P06 gibi kaynak kaydında sorun bulunan vakalarda Analist yeni bir ödeme durumu uydurmaz.


[Yetkiliye aktarım testleri](../tests/test_handoff.py) kapsam dışı istekleri, sipariş numarası ile tutarın ayrımını, onay alınmadan mesajın kaydedilmemesini, görevli yanıtını ve süre aşımını sınar. Bu kontroller sınıflandırıcının doğruluk yüzdesini ölçmez.

## Müşteri sohbetinde gerileme testleri

Tutarı kod sanma, reddedilen konuyu seçme, çift tahsilat itirazını normal ödeme kabul etme ve genel iade süresini mevcut iade başvurusuyla karıştırma hatalarını önceki sunum sürümünde gözledik. Belge aramada ilgili kaynağın bulunması tek başına doğru yanıtı sağlamadı. Bu nedenle müşteriye gösterilen son metni ve sipariş kodunu da sınadık.

| Soru | Beklenen davranış | Kanıt |
| --- | --- | --- |
| 1002 TL ödedim, siparişim nerede? | 3101 seçili kalır. Tutarı doğrulamadan ödeme ve teslimat durumunu söyler. | 1. satır |
| İade istemiyorum, kargom nerede? | İadeden söz etmez. | 2. satır |
| İki çekim olabilir mi? | Kayıtların karşılaştırılmasını önerir. Destek isteğini kullanıcı başlatır. | 3. satır, PAY-02 |
| İade için kaç günüm var? | Sipariş seçimi olmadan da teslimden itibaren 14 gün yanıtını verir. | 4–5. satırlar, RET-01 |

[95 kurgu mesaj](../evaluation/chat_cases.csv) geliştirme sırasında seçildi. Yerel modellerle birer kez çalıştırıldığında 95 mesajın tamamı tanımlanan kontrolleri geçti. [Sonuç tablosunda](sohbet-kontrol.csv) her satırın seçili siparişi, çıkan kodu, yanıtı, doğrulanan kaynak kimliği varsa kaynağı, destek düğmesi ve süresi yer alır. Düğme sütunundaki 1 aktarım seçeneğinin sunulduğunu ifade eder. Hiçbir denemede gerçek müşteriye ulaşılmadı.

[Kontrol betiği](../scripts/check_chat.py) kodu, yanıtta beklenen ve yasaklanan ifadeleri, beklenti tanımlandığında da kaynağı ve düğmeyi denetler. Tüm yanıtın anlamını kendi başına puanlayamaz. İlk 80 örnek geçtikten sonra ek denemelerde farklı söylenen çift çekim ve iade reddi gibi sorunlar çıktı. Bunları düzelttik ve 15 ek mesajı aynı sete aldık. Sonuç bağımsız model doğruluğu veya tüm serbest sorular için garanti vermez. Sonraki değerlendirmede geliştirmede kullanılmamış soruları bağımsız kişilerin etiketlemesi gerekir.

Bu koşuda ortanca işlem süresi 1,30 sn, en uzun süre 2,52 sn. Süreler Python sohbet çağrısından müşteri metninin hazırlanmasına kadardır. Tarayıcı ve ilk kurulum süresi dahil değildir. Bazı sorular model çağrısı gerektirmez. Yerel modeller hazırken proje kökünde şu komutla yeniden ölçülebilir.

    python scripts/check_chat.py > yerel-sonuclar.csv

Ayrı olarak 134 Python testi ve Playwright ile Chrome ve WebKit akışları geçti. [Hatalı sınıflandırıcı denemeleri](../tests/test_chat_safety.py) modelin yanlış konu seçtiği durumları da içerir. [Tarayıcı testi](../tests/browser.cjs) dört örneği sohbet ekranında dener. Önceki sunum ve videolardaki sayılar o tarihteki çalışmalara aittir.
