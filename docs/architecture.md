# Bir sorunun izlediği yol

P01’de ürün kontrolden geçmiştir. Ödeme kaydında `pending` vardır ve işlem referansı yoktur. Bu tutarlı bir bekleme durumudur. Müşteriye paranın henüz gönderilmediği açıklanır. P06’da aynı ödeme durumunun yanında tamamlanmış bir işleme ait referans vardır. Bu çelişki görevli incelemesi gerektirir.

```mermaid
flowchart TD
  UI[Yardım merkezi] --> M[Sipariş kodu ve konu kontrolü]
  M -->|Gerekirse| Q[Qwen3 4B ve konu doğrulama] --> D1[Talep türü]
  M -->|Açık talep| D1
  D1 -->|Sipariş durumu| Y[Python / kayıt yanıtı]
  D1 -->|Genel politika veya çift çekim| J
  D1 -->|Belirsizlik veya itiraz| U
  Y --> J[Semantik arama ve uygunluk kontrolü]
  J -->|Uygun belge| L[Qwen3 4B / belge açıklaması]
  L --> Z[Kaynak cümlesini doğrula] --> U[Müşteri yanıtı]
  J -->|Belge yok| U
  P[İç panel] -->|Ajan testi| C[Koordinatör / plan]
  C --> O[Sipariş uzmanı]
  C --> K[Politika uzmanı]
  O --> G[MCP / get_order] --> A[Yerel sipariş API]
  K --> S[MCP / search_policy] --> R[Belge araması]
  A --> E[Ortak kanıtlar]
  R --> E
  E --> F[Uygun geri bildirim örneği]
  F --> D[Koordinatör / taslak]
  D --> V[Denetçi]
  V --> H[MCP / gerekirse taslak devir]
  H --> B[Python kayıt kontrolü]
  V --> B
  A -->|Eksik veya çelişkili kayıt| B
  C -.-> T[Analist / olay kontrolü]
  O -.-> T
  K -.-> T
  D -.-> T
  V -.-> T
  T -.->|En fazla bir ek deneme| X[Hata veren rol]
  B --> W[Ajan testi sonucu]
```

Şema görev ilişkilerini gösterir. Uzmanlar plandaki sırayla çalışır. Geçersiz sipariş kaydı sonraki adımları durdurabilir. P01’in hatasız akışında dört rol aynı yerel modeli beş kez çağırır. Beşinci rol olan Analist Ajan olay kayıtlarını Python kurallarıyla değerlendirir.

| Soru | Dosya ve satır | Açıklama |
| --- | --- | --- |
| Akış nerede? | [agents.py 211–224](../src/supportlab/agents.py#L211-L224) | Plan, araç listesi, uzmanlar ve denetim. |
| Uzman ne yapıyor? | [agents.py 99–148](../src/supportlab/agents.py#L99-L148) | İzinli aracı çağırır. Doğruladığı kaydı ortak kanıtlara ekler. |
| Alt görevleri kim seçiyor? | [agents.py 79–97](../src/supportlab/agents.py#L79-L97) | Koordinatörün planı doğrulanır. İade sorusu için iki uzman da gerekir. |
| MCP nasıl bağlanıyor? | [mcp_client.py 10–19](../src/supportlab/mcp_client.py#L10-L19) | Yerel MCP süreci standart girdi ve çıktı üzerinden bağlanır. |
| Sipariş ve politika nereden geliyor? | [mcp_server.py 14–44](../src/supportlab/mcp_server.py#L14-L44) | get_order ve search_policy veri sağlar. draft_handoff gönderilmeyen taslak üretir. |
| Arama nasıl puanlanıyor? | [rag.py](../src/supportlab/rag.py#L65-L84) · [vectors.py](../src/supportlab/vectors.py) | SQLite içindeki 20 vektörü kosinüs benzerliğiyle karşılaştırır. Yalnızca kosinüs benzerliğiyle sıralar. 0,50 eşiğini karşılayan en fazla üç belge döndürür. |
| Bellek ne yapıyor? | [feedback.py 16–54](../src/supportlab/feedback.py#L16-L54) | Koşullar, onay ve belge özeti eşleşirse geçmiş örnek eklenir. Model ağırlıkları güncellenmez. |
| Kanıt prompt’a nerede giriyor? | [agents.py 150–181](../src/supportlab/agents.py#L150-L181) · [local_llm.py 8–20](../src/supportlab/local_llm.py#L8-L20) | Koordinatörün ortak verisi JSON’a dönüşür. Ollama sistem talimatını ve kullanıcı bağlamını alır. |
| Son kararı kim kontrol ediyor? | [agents.py 182–208](../src/supportlab/agents.py#L182-L208) · [run_presentation.py 135–151](../run_presentation.py#L135-L151) | Denetçi taslağı inceler. Yerel uygulama ayrıca sipariş kurallarına göre kontrol yapar. |

P02’de başarısız bir ödeme için yalnız devir kararının doğru olması yetmez. Denetçinin onayladığı bir metin de müşteriye beklemesini önerebilir. Bu yüzden yerel uygulama, iade veya ödeme sorusu olarak tanınan canlı taleplerde [iş kuralının](../src/supportlab/returns.py) doğrulanmış açıklamasını kullanır. Ekrandaki **İade iş kuralı** satırı bu müdahaleyi gösterir.

## Beşinci rol nasıl çalışıyor?

[Analist Ajan](../src/supportlab/analyst.py) çalışmanın başında boş bir olay listesi açar. Her olayda rol, durum, hata kodu ve başlangıçtan beri geçen milisaniye bulunur. Analist müşteri metnini, ödemeyi, sipariş numarasını ve model yanıtını okumaz. Hata koduna göre hazır yönergeler arasından seçim yapar.

[think](../src/supportlab/agents.py#L42-L62) çıktıyı doğrular ve sonucu kaydeder. Analist, örneğin `order_id` hatasında yalnız sipariş uzmanına `shared.order_id` alanını kullanmasını söyler. Sistem bu talimatı aynı rolün bir sonraki model çağrısına ekler. Yeni çıktı aynı kontrolden geçerse Analist düzeltmeyi kaydeder. Bir istekte toplam bir ek deneme vardır. Model erişim hatasında otomatik tekrar yoktur. Eksik veya çelişkili ödeme kaydını yalnız görevli inceleyebilir.

Analist, işlem sırasında olay geldikçe çalışır. İşlem bitince sunucuda kalıcı olay geçmişi tutmaz. Denetçi yanıtın anlamını ve kanıtlarını kontrol eder. Analist biçim ve araç girdisi hatalarını izler. Python ödeme kuralı ayrıca son açıklamayı belirler.

## P01’i inceleyin

[Kaydedilmiş istek](../presentation/prova.json) içinde `draft_prompt.system` ve `draft_prompt.user` alanlarını karşılaştırın. İkinci alanda sipariş kaydı, RET-02 metni ve eşleşen FB-001 örneği yer alır.

P01 örneğinde politika uzmanının MCP üzerinden gönderdiği sorgu “iade ürün kontrolü ödeme” olduğunda sonuçlar aşağıdaki gibidir. Qwen3 Embedding ve SQLite / sqlite-vec ile yapılan [semantik aramadan](arama.md) RET-02, REF-01 ve PAY-01 geldi. Koordinatör taslak için bu belgelerin metinlerini alır. İş akışını Python yönetir.


## Müşteri ekranı

[customer.js](../presentation/customer.js) mesajı ve seçili kodu aynı sunucudaki /api/chat yoluna gönderir. [customer.py](../src/supportlab/customer.py) içindeki chat önce açık kart ve doğrulama kodu kalıplarını kontrol eder. [Sipariş ayrıştırıcı](../src/supportlab/order_codes.py) para tutarını, tanınan tarihleri ve kartın son dört hanesi gibi bağlamları kod aramasından çıkarır. Örneğin seçili sipariş 3101 iken “1002 TL ödedim” aynı siparişte kalır. Ayrı yazılan #1002 veya tek başına 1002 seçimi değiştirir. Farklı, belirsiz bir kod cümleye karışırsa sipariş okunmadan açıklama istenir.

[Konu kontrolü](../src/supportlab/intent.py) açıkça reddedilen isteği ayıklar. “İade istemiyorum” iade durumunu tetiklemez. “Teslim almadım” ise bir sorundur. Açıkça ayırt edilebilen durumları Python yönlendirir. Diğerlerinde Qwen3 4B bir konu önerir. Python öneriyi asıl taleple karşılaştırır. Dil kuralları her Türkçe ifadeyi kapsamaz. Tutar itirazı veya müşterinin tanımadığı işlemde satış onayı verilmez.

Genel şartlar için sipariş okunmaz. Örneğin RET-01 belgesinden doğrulanan cümledeki gün sayısı iade talebi süresini verir. Bu sayı bankanın parayı yatıracağı zamanı belirlemez. Çift çekim şüphesinde PAY-02 işlemleri karşılaştırma yolunu açıklar. Siparişin ödendiği bilgisi tahsilat sayısını kanıtlamaz. Uygun belge doğrulanamazsa sistem ayrıntı uydurmadan destek önerir.

Siparişe özgü bir soruda fetch_order, 18 Kasım tarihli yerel kurgu kaydını okur. respond durum metnini hazırlar. İade kuralı iki akış için [returns.py](../src/supportlab/returns.py) içinde ortaktır. Belirsiz ve kapsam dışı sorularda belge açıklaması istenmez.

[Sohbet RAG akışında](../src/supportlab/chat_rag.py) konu veya işlem durumu arama sorgusuna bağlam sağlar. Qwen3 Embedding ve sqlite-vec en fazla üç belgeyi kosinüs benzerliğiyle getirir. Sistem daha sonra siparişe uymayan bölümleri eler. Bu filtre sıralama puanı vermez. Örneğin ürün kontrolü tamamlanınca ürünün depoya gelmesini bekleten bir açıklama gösterilmez.

Belgeyi açıklayan Qwen3 4B isteğinde system talimatına eşlik eden user mesajı soruyu, doğrulanmış açıklamayı ve uygun belge cümlelerini içerir. JSON şeması açıklamayı bu cümlelerle sınırlar. Model bir cümleyi aynen aktarır. Python eşleşmeyi tekrar doğrular ve kaynak kimliğini ekler. Bu, alıntıya dayalı RAG uygulamasıdır. Sohbet MCP çağırmaz. İşlem kaydını değiştirme yetkisi yoktur.

Kayıt sorularında arama veya açıklama çağrısı başarısız olursa doğrulanmış durum gösterilir ve destek seçeneği sunulur. İlk sınıflandırıcıya erişilemezse müşteri yeniden deneyebilir veya mesajını yetkiliye iletebilir. Kaynak cümlesi için onaylı bir müşteri açıklaması varsa [public_reply](../src/supportlab/customer.py#L190) bunu ekler. Kaynak, prompt ve kayıt yalnızca iç incelemede kullanılır. Belgeler değişirse [sürüm özetleri](../data/chat_policy_versions.json) ve scope içindeki cümle sıraları kontrol edilene kadar değişen metin açıklamaya alınmaz.

[Sunucu](../run_presentation.py#L194) müşteriye sohbeti ve isteğe bağlı aktarımı sunar. Sohbet yanıtında code, answer ve gerekirse offer alanı bulunur. Sipariş değişince geciken yanıtlar yok sayılır. İç panel ayrı bir işlemde `--staff` ile açılır. Burada P01–P06 elle seçilir. Her sunucunun kendi işlem kilidi vardır. İki sunucu da yalnız bu bilgisayardan erişilebilir. Port ayrımı kullanıcı yetkilendirmesi sağlamaz.

## Yetkiliye iletme

Konu kontrolünden sonra Python doğrudan görevli istekleri ve kapsanmayan talepleri ayırır. Diğer ve belirsiz sınıflarında sipariş okunmaz. İlgili belge bulunamaması, kontrol gerektiren iadeler veya hasar gibi durumlarda da inceleme seçeneği sunulur. Butonu göstermek mesaj iletmez.

Onaydan sonra /api/handoff yalnızca son mesajı ve varsa sipariş kodunu rastgele bir kimlikle local/handoff.sqlite3 içinde saklar. /api/requests ve /api/reply görevli sunucusundadır. Müşteri yalnızca kendi talep kimliğiyle /api/handoff/status üzerinden tek yanıtı alır. Sohbet yanıtı alınca veya talep kapatılınca /api/handoff/close kaydı siler. 15 dakikayı geçen kayıtlar sonraki kuyruk işleminde silinir. Bu yerel gösterim bir müşteri hesabına bağlı değildir.

## Görevli ekranı

[İade masası](../presentation/desk.js) ayrı bir model çağrısı yapmaz. [inbox](../run_presentation.py#L379) sık kullanılan altı denemenin sipariş kanıtını, sorusunu, son metnini ve devir kararını güncel kuralla doğrular. Eşleşme yoksa listeyi açmaz. İşlem önerileri Python karar koduna göre belirlenir. Görevli notu model belleğine eklenmez.

Canlı denemede ajanlar planı, araç sorgularını, uygunsa taslağı ve denetimi yürütür. Ödeme durumunda doğru kaynak göstermek doğru cümle kurulduğunu kanıtlamaz. Bu nedenle tanınan iade sorularında son müşteri metnini ve devir kararını sipariş kuralı belirler. Önceki deney kayıtları değiştirilmiyor.

Gerçek bir pilot öncesinde müşteri yetkilendirmesi, çalışan rolleri, kayıt geçmişi ve sağlayıcı bağlantısı gerekir. Önce salt okunur gölge denemede uzmanlarla yanlış ödeme teyidi, atlanan inceleme, gereksiz devir ve talep başına süre ölçülmelidir. Aynı sorularda yalnız kural kullanan sistemle karşılaştırma yapılmadan ajanların iş yükünü azalttığı söylenemez.

## Hızlı durum ve tam analiz

**Yeni çalışma** modunda çalıştır düğmesine basıldığında tarayıcı iki yerel POST isteği başlatır. İkisi de aynı senaryo ve sipariş numarası doğrulamasından geçer. İade ve ödeme sorularını basit sözcük kuralları tanır. Bu kontrol serbest metinde bazı ifadeleri kaçırabilir. İade dışındaki sorularda ilk mesaj gösterilmez.

- `/api/quick` seçilen kurgu kaydını bellekte okur ve `assess_return` iş kuralını uygular. Model, MCP, belge araması veya önceden üretilmiş yanıt kullanmaz. İstek ve sipariş kimliği uyuşmazsa tarayıcı bu sonucu göstermez.
- `/api/run` tam ajan akışını yürütür. Sipariş uzmanı MCP aracına, araç yerel HTTP sipariş API’sine gider. Politika uzmanının sorgusu, MCP üzerindeki `search_policy` ile `semantic_search` fonksiyonuna gider. Kaynaklar ve varsa onaylı örnek modele bağlam olur. Tanınan iade sorularında canlı denetçi ikinci müşteri metni oluşturmadan taslağı, devir kararını ve kaynakları değerlendirir. Ödeme açıklaması ve son devir kararı Python kuralına bağlıdır. İlk istek ve bu akış aynı sabit kurgu siparişini kullanır.
- İlk süre tarayıcıdaki isteğin başlangıcından yanıtı alıp doğrulamaya kadar geçer. Tam akış süresi sunucuda `run_local` içinde ölçülür. Model aşaması süreleri Ollama’nın yanıtından gelir. Bu değerler farklı ölçümlerdir, ilk süreyle tam süre toplanmaz.
- Canlı servisler farklı anlarda güncellenebilen kayıtlar kullanırsa sürüm kontrolü ve yeniden doğrulama gerekir. Bu demo gerçek bir banka hesabını sorgulamaz.
