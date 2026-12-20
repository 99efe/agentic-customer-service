# Agentic Customer Service

**[Abdullah Kanbur](https://github.com/jrscherzinger) ve [Efe Öztürk](https://github.com/99efe)**

Kurgu bir mağazada iade durumunu açıklayan beş ajanlı Python uygulaması. Müşterinin “Ürün kontrolden geçti. Param yattı mı?” sorusunu sipariş kaydı ve şirket belgeleriyle değerlendirir. Müşteri isterse son mesajını yerel görevli paneline aktarabilir. Gerçek para transferi veya harici destek bağlantısı yoktur.

[Müşteri sohbeti](demo/Musteri_Sohbeti.mp4) · [P01 ve P06 ajan demosu](demo/Sistem_Demosu.mp4) · [PowerPoint](demo/Agentic_AI.pptx) · [Kod ve prompt tablosu](docs/kod.md) · [Mimari ve kod](docs/architecture.md) · [Deneyler](docs/evaluation.md) · [Sunum akışı](docs/demo.md)

## İade Masası

**Yardım merkezi** müşteri ekranıdır. On kurgu siparişten birini seçin veya mesajınızda kodu #3101 biçiminde yazın. Genel iade süresini sipariş seçmeden de sorabilirsiniz. Örneğin 3101 ile önce “Parayı gönderdim, hesabınızda mı?” ardından “İadem ne durumda?” diye sorun. Satış ödemesi alınmış, iade ödemesi bekliyor. Kod değişince konuşma temizlenir. Sohbet geçmişi modele gönderilmez.

[Müşteri sohbetinde](src/supportlab/customer.py) [Sipariş kodu](src/supportlab/order_codes.py) tutardan ve tarihten ayrılır. [Türkçe denetimler](src/supportlab/intent.py) açık istekleri ve itirazları ayırır. Diğer sorularda Qwen3 4B konu önerir. Python, öneriyi soruyla karşılaştırır ve ödeme durumunu kayıttan doğrular. [Sohbet RAG akışı](src/supportlab/chat_rag.py) uygun belge cümlelerini Qwen3 4B’ye gönderir. Python seçilen cümleyi doğrular. [public_reply](src/supportlab/customer.py#L190) varsa onaylı açıklamayı ekler. Yanıtta sipariş numarası, metin ve gerektiğinde destek düğmesini gösteren bir işaret bulunur.

**Kod üzerinden gösterim** için VS Code’da [3101 örneğini](artifacts/semantic-review/Chat_3101.json) açın. Aynı soruyu yeniden çalıştırmak için yerel modeller açıkken proje kökünde `python scripts/inspect_chat.py 3101 "İadem ne durumda?"` komutunu kullanın. Bu ayrı bir denemedir. Otomatik sohbet geçmişi tutulmaz. Müşterinin yetkiliye gönderdiği mesaj geçici olarak yerel kuyrukta saklanır.

## Yetkiliye iletme

Aynı proje klasöründen hem Baslat.command hem de scripts/Sunum_Paneli.command dosyasını açın. “Garanti sürem ne kadar?” yazın. Düğmeye dokunmadan görevli ekranına mesaj düşmez. **Yetkiliye ilet** seçilince **Talepler → Yetkiliye iletilenler** alanına son mesaj ve varsa sipariş kodu gelir. Görevli kendi yanıtını yazar. **Yanıtı gönder** seçilince yanıt aynı sohbette görünür. Tek talebin bir görevli yanıtı vardır. Sohbeti açık tutun.

“Geldi mi?” gibi belirsiz bir soruda önce açıklama istenir. Mevcut ve tutarlı bir kayıttan doğrulanan durumu semantik arama değiştiremez. 0,50 eşiği şirket belgesinin kosinüs benzerliğine aittir. Sınıflandırıcı konu etiketi verir.

[Geçici kuyruk](src/supportlab/handoff.py) çevrim dışı kayıtlı HTML’de çalışmaz. Yalnızca kurgu bilgilerle kullanın. **Yeni sohbet**, sipariş değiştirme veya **Talebi kapat** mevcut talebi kapatır. Açık kalan istekler 15 dakika sonra ilk kuyruk işleminde temizlenir. Dağıtım paketine local/ klasörünü dahil etmeyin.

## İç sunum paneli

[Sunum_Paneli.command](scripts/Sunum_Paneli.command) ayrı bir yerel sunucu açar. 3101–3106 için sırasıyla P01–P06 vakalarını seçin. [Ajan testi](src/supportlab/agents.py) MCP ve Qwen3 8B ile ayrı çalışır. Bu yerel prototip yalnız kurgu veriler içindir. Gerçek müşteri hesabı, kimlik doğrulama ve sipariş sahipliği kontrolü içermez.

**Talepler** altı kurgu örneği ve o çalışmalara ait kanıtları açar. P06 ile P01’i karşılaştırın. İki kayıtta da ödeme bekliyor. Yalnız P06’da ödeme durumuyla çelişen bir referans var. **Devir özeti** inceleme gereken kayıtları ve sekme içindeki notları toplar. Ödeme, mesaj ve kalıcı kayıt işlemi yapılmaz.

**Ajan testi** aynı vakayı yerel modelle yeniden çalıştırır veya önceki deneyleri açar. **Deney sonuçları** devir kararlarını ve bellek karşılaştırmasını gösterir. Talepler ekranındaki kısa talimat kayıtları, ajan testindeki önceki kayıtlar ve canlı sonuçlar farklı çalışmalardır.

**Belge arama** ekranında “Çantamın fermuarı bozuk geldi.” sorusunu deneyin. Sistem 20 belgenin vektörlerini yalnızca kosinüs benzerliğine göre sıralar. 0,50 eşiğini karşılayan en fazla üç belgeyi gösterir. [Sunumda nasıl açıklanır?](docs/arama.md) · [20 sorunun sonuçları](docs/arama-sonuclari.txt)

## Hızlı başlangıç

```sh
git clone https://github.com/99efe/agentic-customer-service.git
cd agentic-customer-service
```

**Kurulumsuz gösterim** için [Kayitli_Demo.html](demo/Kayitli_Demo.html) dosyasını indirip tarayıcıda açın. Varsayılan görünüm altı vakanın 18 Aralık yerel kayıtlarını gösterir. 6 Aralık seçeneğinde her vaka için üç karşılaştırma sürümü bulunur. RAG düğmesi ayrı bir P01 koşusunun gerçek prompt’unu açar. 6 ve 18 Aralık deneyleri önceki sürüme aittir. Ayrı P01 prompt’u ve Sistem_Demosu.mp4 güncel semantik arama sürümündendir. Videolar 18 Aralık sürümünü gösterir. Sonraki sohbet düzeltmelerini [95 mesajlık kontrolde](docs/sohbet-kontrol.csv) inceleyebilirsiniz. Çevrimdışı HTML yeni bir model çağrısı yapmaz. Canlı arama ve sohbet için yerel kurulumu kullanın.

**Yerel web arayüzü** için proje kökünde Python 3.11 veya üstü ile aşağıdaki komutu çalıştırın.

```sh
python3 run_presentation.py
```

[127.0.0.1:8712](http://127.0.0.1:8712/) adresini açın. Ayrı bir terminalde aynı Python ile `python run_presentation.py --staff` komutu iç paneli 8720 portunda başlatır. Model yoksa müşteri videosu ve kayıtlı HTML kullanılabilir. Sunucu Ctrl+C ile kapanır.

[Müşteri sohbeti kontrol sonuçları](docs/sohbet-kontrol.csv) · [Yöntem ve sınırlar](docs/evaluation.md)

## Yeni sorular için kurulum

macOS üzerinde Python 3.12 ve Ollama kullanıldı. Mac'te ilk kurulum için [MacBook_Hazirla.command](scripts/MacBook_Hazirla.command) dosyasını çalıştırabilirsiniz. İndirilecek bileşenler için önce onay ister. Sonraki açılışlarda [Baslat.command](Baslat.command) yeterlidir. Başlatıcı 8712, 8713 ve 8714 portlarını sırayla kontrol eder. Açılan sekmedeki adresi izleyin.

Elle kurulum için normal Ollama hizmeti çalışırken proje kökünde şu komutları kullanın. İlk kurulum internet gerektirir. Qwen3 4B, Qwen3 8B ve Qwen3 Embedding 0.6B birlikte yaklaşık 8,5 GB yer kaplar.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
ollama pull qwen3:4b
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
```

Mac başlatıcısını kullanmıyorsanız ilk terminalde model hizmetini, ikinci terminalde uygulamayı çalıştırın.

```sh
OLLAMA_HOST=127.0.0.1:11435 OLLAMA_NO_CLOUD=1 ollama serve
```

```sh
.venv/bin/python run_presentation.py
```

Görevli paneli için üçüncü terminalde proje klasöründen aşağıdaki komutu çalıştırın.

```sh
.venv/bin/python run_presentation.py --staff
```

[Görevli panelinde](http://127.0.0.1:8720/) **Ajan testi** sekmesinden **Yeni çalışma** seçeneğini açın. İlk iade durumu seçili kurgu kaydı ve Python kuralından gelir. Ajanlar tamamlanınca **Süreler** bölümünde aşamaları inceleyin. P01 için “DEMO-3101 numaralı iademin ürün kontrolü uygunmuş. Paramın şu anki durumu nedir?” sorusunu deneyin. Yalnızca sunulan kurgu siparişleri kullanın. Terminali açık bırakın.

## P01 üzerinden kodu takip edin

1. [Akış · agents.py 211–224](src/supportlab/agents.py#L211-L224) — Koordinatör bir plan çıkarır. Python, iade ödemesi için iki uzman seçildiğini doğrular. Uzmanlardan biri kaydı doğrulayamazsa akış erken durur.
2. [Araçlar · mcp_server.py 14–32](src/supportlab/mcp_server.py#L14-L32) — Sipariş uzmanı get_order ile kaydı okur. Politika uzmanı search_policy ile şirket belgelerinde [semantik arama](src/supportlab/rag.py#L65-L84) yapar.
3. [Taslak ve denetim · agents.py 150–208](src/supportlab/agents.py#L150-L208) — Koordinatör kanıtları ve varsa onaylı örneği kullanarak taslak yazar. Denetçi taslağı kanıtlarla karşılaştırır. Dört rol aynı yerel modeli kullanır. P01’de koordinatör iki kez çalıştığı için beş metin üretim çağrısı görülür. Arama için yapılan embedding çağrısı ayrıca gerçekleşir.
4. [Ödeme kontrolü · run_presentation.py 135–151](run_presentation.py#L135-L151) — Ödeme sorularında son metni [sipariş kuralı](src/supportlab/returns.py) belirler. P01’de ödeme bekliyor ve tamamlanmış işlem referansı yok. P06’da bekleme durumuyla referans çelişiyor. Sistem görevli incelemesi önerir. Otomatik mesaj göndermez.

## Analist Ajan

**Ajan testi** bölümünde **Analist Ajan · Hata provası** düğmesini açın. P01 kaydında sipariş uzmanının ilk çıktısına test amacıyla yanlış numara ekledik. Araç henüz çalışmadan numara kontrolü hata kaydetti. Analist, uzmana doğru alanı gösterdi. Uzman yeni bir yanıt verdi. İkinci çıktı kontrolden geçti ve araç yalnızca DEMO-3101 siparişini okudu.

**Yeni çalışma** seçeneğinde her istek kendi olay günlüğünü tutar. Sonuçta **Analist Ajan** satırını açın. Eski deneyler ilk haliyle duruyor.

Aynı kontrollü denemeyi yerel model açıkken proje kökünde `.venv/bin/python scripts/analyst_demo.py` ile tekrar çalıştırabilirsiniz. Terminale yeni olaylar yazılır. Kayıtlı prova değişmez.

## VS Code ve testler

Kök klasörü VS Code ile açın. Python yorumlayıcısı olarak projenin `.venv` ortamını seçin. Hazır iMac kurulumunda `local/runtime.txt` varsa orada yazan klasördeki `.venv/bin/python3` de kullanılabilir. Başlatıcıdan sonra [Mac kontrolünü](scripts/Mac_Kontrol.command) çalıştırın. Python Debugger kuruluysa Run and Debug menüsünde sohbet, iç panel, üç örnek ve testler için altı seçenek bulunur. Mac üzerinde [Kodlari_Ac.command](scripts/Kodlari_Ac.command) temel kaynakları ilgili satırlarda açar.

```sh
.venv/bin/python run_tests.py
.venv/bin/python scripts/inspect_evidence.py P01
.venv/bin/python scripts/inspect_evidence.py P06
```

Testler yerel HTTP bağlantısı açar. Entegrasyon testlerinde 11435 portunda Qwen3 Embedding modeli ve güncel sqlite-vec dizini gerekir. İkinci ve üçüncü komut sipariş API’sini, politika aramasını ve iş kurallarını çalıştırır. Belge araması embedding modelini kullanır, yanıt üreten modeli çağırmaz. `--direct` parametresi MCP’yi atlayarak aynı Python işlevlerini çağırır.

Tarayıcı kontrolü isteğe bağlıdır. Node.js, Playwright, Google Chrome ve Playwright WebKit kurulu bir test ortamında, iki sunucu da açıkken `PORT=8712 STAFF_PORT=8720 node tests/browser.cjs` çalıştırın. Başlatıcı farklı port açtıysa değerleri güncelleyin. Bu araçlar sunum için gerekmez.

## Dizinler

| Yol | İçerik |
| --- | --- |
| [src/supportlab](src/supportlab/) | Ajanlar, MCP, RAG, sipariş API’si, bellek ve iade kuralları |
| [run_presentation.py](run_presentation.py) | Yerel web sunucusu ve yanıtın son kontrolü |
| [presentation](presentation/) | Web arayüzü ve kaydedilmiş yerel prompt örneği |
| [data](data/) | Kurgu siparişler, şirket belgeleri ve onaylı örnek |
| [evaluation](evaluation/) | Deney soruları, karşılaştırma koşulları ve referans kararları |
| [artifacts](artifacts/) | Tarihli deneyler ve semantic-review içinde güncel P06 |
| [scripts](scripts/) | Kurulum, kanıt inceleme ve deney araçları |
| [tests](tests/) | Birim ve entegrasyon testleri |
| [docs](docs/) | Mimari, kurulum sonrası kullanım ve değerlendirme |
| [demo](demo/) | PowerPoint, video ve çevrimdışı tarayıcı demosu |

## Kapsam ve sınırlamalar

Sunum sürümü yerel çalışır. Önceki haricî model deneylerinin sonuçları artifacts klasöründedir. Ücretli deneylerin çalıştırma araçları ayrı arşivde saklanır. Kimlik bilgileri, sanal ortam, model ağırlıkları ve kişisel notlar pakete dahil değildir.

Sonuçlar kurgu vakalarla sınırlıdır. Gerçek müşteri hesaplarında kimlik ve sipariş sahipliği doğrulaması gerekir. Kurulumu macOS üzerinde denedik. Windows ve Linux üzerinde çalıştırmayı henüz doğrulamadık.
