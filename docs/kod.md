# Kod ve prompt tablosu

VS Code’da ⌘P ile dosya adını, ardından iki nokta ve satır numarasını yazın. Örneğin `agents.py:211`. Aşağıdaki bağlantılar proje köküne göre kaynak dosyalarını gösterir.

| Adım | Kaynak | İşlev |
| --- | --- | --- |
| Sipariş numarasını ayırma | [src/supportlab/order_codes.py 6–40](../src/supportlab/order_codes.py#L6-L40) | Tutar ve tarihleri ayırır. İki olası sipariş varsa kayıt açmaz. |
| Müşterinin konu prompt’u | [src/supportlab/customer.py 27–43](../src/supportlab/customer.py#L27-L43) | Qwen3 4B talebi bir konu etiketiyle ifade eder. |
| Konu seçimi | [src/supportlab/customer.py 60–66](../src/supportlab/customer.py#L60-L66) | Önce açık durumlar ayrılır. Diğer sorularda model önerisi Türkçe kontrollerden geçer. |
| Reddedilen konu ve itirazlar | [src/supportlab/intent.py 11–63](../src/supportlab/intent.py#L11-L63) | İade istememeyi teslim almamaktan ayırır. Ödeme itirazı, normal ödeme teyidini durdurur. |
| Model önerisini denetleme | [src/supportlab/intent.py 93–129](../src/supportlab/intent.py#L93-L129) | Yanlış etiketin para akışını değiştirmesini önlemek için soruyla karşılaştırır. |
| İade süresi ve çift çekim | [src/supportlab/customer.py 116–144](../src/supportlab/customer.py#L116-L144) | Süreyi RET-01 cümlesinden alır. PAY-02 ile inceleme önerir. Bu adım sipariş okumaz. |
| Sohbet akışı | [src/supportlab/customer.py 147–187](../src/supportlab/customer.py#L147-L187) | Soruya göre genel belgeye, siparişe veya destek seçeneğine yönlendirir. |
| Sohbet RAG talimatı | [src/supportlab/chat_rag.py 12–15](../src/supportlab/chat_rag.py#L12-L15) | Qwen3 4B uygun bir kaynak cümlesini seçer. |
| Belge ve kayıt uyumu | [src/supportlab/chat_rag.py 24–77](../src/supportlab/chat_rag.py#L24-L77) | Konu veya kayıt durumu, kullanılabilecek cümleleri sınırlar. Belgeler yalnız semantik puanla sıralanır. |
| Sohbet RAG çağrısı | [src/supportlab/chat_rag.py 80–119](../src/supportlab/chat_rag.py#L80-L119) | Alıntının kaynağı ve belgenin onaylı sürümü doğrulanır. |
| Müşteriye giden yanıt | [src/supportlab/customer.py 190–225](../src/supportlab/customer.py#L190-L225) | Sohbet ekranına yalnız müşteri yanıtı, kod ve gerektiğinde destek seçeneği gönderilir. |
| Onaylı aktarım | [src/supportlab/handoff.py 13–46](../src/supportlab/handoff.py#L13-L46) | Yalnız müşteri düğmeye bastığında son mesaj ve varsa sipariş kodu yerel kuyruğa yazılır. |
| Plan talimatı | [src/supportlab/agents.py 21–29](../src/supportlab/agents.py#L21-L29) | Koordinatörün hangi işi kime vereceğini anlatan talimat. |
| Akış | [src/supportlab/agents.py 211–224](../src/supportlab/agents.py#L211-L224) | Plan, izinli araçlar, sırayla uzmanlar ve erken durma. |
| Araçlar | [src/supportlab/mcp_server.py 14–44](../src/supportlab/mcp_server.py#L14-L44) | get_order siparişi okur. search_policy belge bulur. draft_handoff devir taslağı hazırlar. |
| Sorgu vektörü | [src/supportlab/vectors.py 18–27](../src/supportlab/vectors.py#L18-L27) | Ollama ile metni sayılara çeviriyoruz. |
| Vektör dizini | [src/supportlab/vectors.py 46–72](../src/supportlab/vectors.py#L46-L72) | SQLite ve sqlite-vec ile saklama, sürüm kontrolü ve kosinüs uzaklığı. |
| Belge seçimi | [src/supportlab/rag.py 65–84](../src/supportlab/rag.py#L65-L84) | Sadece semantik sıralama. Eşik 0,50 ve en fazla üç sonuç. |
| Uzmanın talimatı | [src/supportlab/agents.py 114–120](../src/supportlab/agents.py#L114-L120) | Uzman görevine uygun araç ve girdileri seçer. |
| Ortak kanıt | [src/supportlab/agents.py 133–148](../src/supportlab/agents.py#L133-L148) | Sipariş ve bulunan politika metinleri shared içindeki evidence alanına girer. |
| Bellek | [src/supportlab/feedback.py 16–54](../src/supportlab/feedback.py#L16-L54) | Onay, konu, durum ve belge özeti uyumu aranır. |
| Taslak talimatı | [src/supportlab/rag.py 14–35](../src/supportlab/rag.py#L14-L35) | Kanıtlardan nasıl yanıt yazılacağını belirler. |
| Koordinatör | [src/supportlab/agents.py 150–181](../src/supportlab/agents.py#L150-L181) | Bağlam ve varsa onaylı örnekle taslak ister. |
| Denetçi | [src/supportlab/agents.py 184–194](../src/supportlab/agents.py#L184-L194) | Taslağı kanıtlarla karşılaştırır. |
| Kısa talimatlar | [run_presentation.py 397–403](../run_presentation.py#L397-L403) | Canlı çalışmada role göre eklenen talimatlar. |
| Yerel modele geçiş | [run_presentation.py 119–132](../run_presentation.py#L119-L132) | Role göre talimatı ekler ve çağrıyı hazırlar. |
| LLM isteği | [src/supportlab/local_llm.py 8–18](../src/supportlab/local_llm.py#L8-L18) | system talimatı ve user bağlamı Ollama’ya gider. |
| İade kararı | [src/supportlab/returns.py 8–60](../src/supportlab/returns.py#L8-L60) | İnceleme, bekleyen, başarısız, tamamlanmış ve tutarsız kayıtlar ayrılır. |
| Son kontrol | [run_presentation.py 135–151](../run_presentation.py#L135-L151) | Tanınan iade sorularında müşteriye verilecek son metni doğrulanmış kayıt belirler. |
| Analist | [src/supportlab/analyst.py 26–37](../src/supportlab/analyst.py#L26-L37) | Olay günlüğündeki teknik hataya göre aynı role bir düzeltme ister. |
| Yeniden deneme | [src/supportlab/agents.py 42–62](../src/supportlab/agents.py#L42-L62) | Geri bildirim aynı role döner. Bir çalışmada en fazla bir ek deneme. |

## Çalışma sırasında kaydedilen kanıtlar

[P01](../presentation/prova.json) içinde `draft_prompt.system` ve `draft_prompt.user` alanlarını açın. “iade ürün kontrolü ödeme” sorgusuna gelen belgeler ve kosinüs puanları şöyledir. RET-02 (0,81723) · REF-01 (0,62277) · PAY-01 (0,58075). FB-001, onaylı örnek belleğinden ayrıca gelir. Bir belgenin bağlama girmesi, yanıtta kaynak olarak gösterildiği anlamına gelmez.

[P06](../artifacts/semantic-review/P06.json) sipariş adımında durur. [Analist provası](../presentation/analyst.json) ayrı bir kontrollü hata örneğidir. [Python testleri](../run_tests.py) ve [tarayıcı testleri](../tests/browser.cjs) ayrı çalıştırılır. [Ölçümler](evaluation.md) ve [sunum adımları](demo.md).

[3101 sohbet örneği](../artifacts/semantic-review/Chat_3101.json) ayrı bir test çalışmasından gelir. [HTTP yanıtı](../run_presentation.py#L320) code, answer ve gerekirse offer alanlarını döndürür. [Terminal örneği](../scripts/inspect_chat.py) aynı soruyu tekrar çalıştırır.

[Tarayıcıdaki müşteri kontrolleri](../tests/browser.cjs#L26-L46) · [Hatalı model tahminleriyle denetimler](../tests/test_chat_safety.py) · [Tekrarlanabilir mesaj seti](../evaluation/chat_cases.csv) · [Yerel sonuçlar](sohbet-kontrol.csv)
