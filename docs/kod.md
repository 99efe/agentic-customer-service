# Kod ve prompt tablosu

VS Code’da ⌘P ile dosya adını, ardından iki nokta ve satır numarasını yazın. Örneğin `agents.py:211`. Aşağıdaki bağlantılar proje köküne göre kaynak dosyalarını gösterir.

| Adım | Kaynak | İşlev |
| --- | --- | --- |
| Müşterinin gerçek prompt’u | [src/supportlab/customer.py 20–28](../src/supportlab/customer.py#L20-L28) | Sekiz konu var. Ödeme, kargo ve iade dışında belirsiz istekleri de ayırıyoruz. |
| Görevliye aktarma | [handoff.py](../src/supportlab/handoff.py) · [customer.js](../presentation/customer.js#L83) · [desk.js](../presentation/desk.js) | Müşteri onayı, kuyruk, görevlinin tek yanıtı ve sohbetin kapatılması. |
| Konuyu seçme | [src/supportlab/customer.py 46–85](../src/supportlab/customer.py#L46-L85) | Qwen3 4B sınıflandırması ve ödemenin yönü için Türkçe kontroller. |
| Hızlı sohbet | [src/supportlab/customer.py 125–162](../src/supportlab/customer.py#L125-L162) | Durum kayıttan gelir. Belge alıntısı ayrıca doğrulanır. |
| Sohbet RAG talimatı | [src/supportlab/chat_rag.py 12–16](../src/supportlab/chat_rag.py#L12-L16) | Qwen3 4B için ikinci talimat. |
| Belge ve kayıt uyumu | [src/supportlab/chat_rag.py 22–52](../src/supportlab/chat_rag.py#L22-L52) | Uygun bölümler işlem durumuna bağlıdır. Sıralama yalnız semantiktir. |
| Sohbet RAG çağrısı | [src/supportlab/chat_rag.py 55–94](../src/supportlab/chat_rag.py#L55-L94) | Soru, kayıt açıklaması ve ilgili belge bölümleri modele gider. Alıntı kaynağıyla karşılaştırılır. |
| Müşteriye giden yanıt | [src/supportlab/customer.py 165–197](../src/supportlab/customer.py#L165-L197) | Yanıt ve sipariş numarasına gerekirse yetkiliye iletme seçeneği eklenir. VS Code’da Chat_3101.json dosyasını aç. |
| Plan talimatı | [src/supportlab/agents.py 21–29](../src/supportlab/agents.py#L21-L29) | Koordinatörün hangi işi kime vereceğini anlatan talimat. |
| Akış | [src/supportlab/agents.py 211–224](../src/supportlab/agents.py#L211-L224) | Plan, izinli araçlar, sırayla uzmanlar ve erken durma. |
| Araçlar | [src/supportlab/mcp_server.py 14–44](../src/supportlab/mcp_server.py#L14-L44) | get_order siparişi okur. search_policy belge bulur. draft_handoff devir taslağı hazırlar. |
| Sorgu vektörü | [src/supportlab/vectors.py 18–27](../src/supportlab/vectors.py#L18-L27) | Ollama ile metni sayılara çeviriyoruz. |
| Vektör dizini | [src/supportlab/vectors.py 46–72](../src/supportlab/vectors.py#L46-L72) | SQLite ve sqlite-vec ile saklama, sürüm kontrolü ve kosinüs uzaklığı. |
| Belge seçimi | [src/supportlab/rag.py 64–83](../src/supportlab/rag.py#L64-L83) | Sadece semantik sıralama. Eşik 0,50 ve en fazla üç sonuç. |
| Uzmanın talimatı | [src/supportlab/agents.py 114–120](../src/supportlab/agents.py#L114-L120) | Uzman görevine uygun araç ve girdileri seçer. |
| Ortak kanıt | [src/supportlab/agents.py 133–148](../src/supportlab/agents.py#L133-L148) | Sipariş ve bulunan politika metinleri shared içindeki evidence alanına girer. |
| Bellek | [src/supportlab/feedback.py 16–54](../src/supportlab/feedback.py#L16-L54) | Onay, konu, durum ve belge özeti uyumu aranır. |
| Taslak talimatı | [src/supportlab/rag.py 13–34](../src/supportlab/rag.py#L13-L34) | Kanıtlardan nasıl yanıt yazılacağını belirler. |
| Koordinatör | [src/supportlab/agents.py 150–181](../src/supportlab/agents.py#L150-L181) | Bağlam ve varsa onaylı örnekle taslak ister. |
| Denetçi | [src/supportlab/agents.py 184–194](../src/supportlab/agents.py#L184-L194) | Taslağı kanıtlarla karşılaştırır. |
| Kısa talimatlar | [run_presentation.py 396–402](../run_presentation.py#L396-L402) | Canlı çalışmada role göre eklenen talimatlar. |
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
