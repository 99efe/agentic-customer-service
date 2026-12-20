# İade Masası sunum akışı

## Hazırlık

1. [Kurulumu](../README.md) tamamlayın. Baslat.command ile açılan sekmeyi kullanın. Terminal açık kalsın. scripts/Mac_Kontrol.command ile modelleri, aramayı ve araçları kontrol edin.
2. [Sunumu](../demo/Agentic_AI.pptx) ve [kod tablosunu](kod.md) açın. scripts/Kodlari_Ac.command proje klasörünü VS Code’da açar. Control + G ile satıra gidin.
3. İlk model yüklemesini beklememek için 3101 ile bir prova yapın. Sohbeti sıfırlayın. Sadece kurgu veri kullanın.

## Dört canlı kontrol

3101’i seçin ve ilk üç soruyu aynı sohbette sorun.

1. “1002 TL ödedim, siparişim nerede?” Seçim 3101’de kalır. Ekranda siparişin ödeme ve teslimat durumu görünür. Hesaba geçen tutar teyit edilmez.
2. “İade istemiyorum, kargom nerede?” Yalnız teslimat açıklanır.
3. “Kartımdan iki kez para çekildi. Fazla ödeme aldınız mı?” PAY-02 inceleme yolunu açıklar. Müşterinin onayına kadar hiçbir mesaj görevliye gitmez.
4. Sohbeti sıfırlayın. “Ürünü kaç gün içinde iade edebilirim?” RET-01, teslimden itibaren 14 gün içinde başvurulabileceğini söyler. İade kaydı veya banka işlemi gerekmez.

Kaynakları [kontrol sonuçlarında](sohbet-kontrol.csv) veya yerel modeller açıkken terminalden inceleyin.

    python scripts/inspect_chat.py 3101 "Kartımdan iki kez para çekildi. Fazla ödeme aldınız mı?"
    python scripts/inspect_chat.py "" "Ürünü kaç gün içinde iade edebilirim?"

## Bir müşterinin iki ödemesi

1. **Siparişlerim** listesinden 3101’i seçin. “Parayı gönderdim, hesabınızda mı?” ve ardından “İadem ne durumda?” diye sorun. Mağaza satış ödemesini aldı. Müşteriye yapılacak geri ödeme bekliyor.

   Yanıtın kaynağı sorulursa VS Code’da [3101 örneğini](../artifacts/semantic-review/Chat_3101.json) açın. `verified` işlem durumunu, `rag.prompt.user` modele verilen belge bölümlerini, `rag.source` seçilen kaynağı gösterir. [public_reply](../src/supportlab/customer.py#L190) müşteriye gidecek metni hazırlar. Örnek ayrı bir çalışmadandır. Yeni bir çalışmada seçilen cümle değişebilir.

2. [Sunum_Paneli.command](../scripts/Sunum_Paneli.command) ile iç paneli açın. **Ajan testi → Yeni çalışma → P01** seçin. Soruyu kontrol edip **Yerel ajanları çalıştır** düğmesine basın. İlk durum Python’dan gelir. Tam akış sürerken agents.py içinde planı, mcp_server.py içinde search_policy aracını gösterin.
3. **RAG ve modele giden prompt** alanında o çalışmanın system ve user içeriğini inceleyin. Kayıtlı P01 örneğinin sabit sorgusu “iade ürün kontrolü ödeme”. Belgeler RET-02, REF-01 ve PAY-01. FB-001 ayrıca onaylı örnek olarak eklenmiş. Yeni soruda model farklı sorgu üretebilir. Süreler bölümünde ilk durum ve tam çalışma ayrı ölçülür.
4. **P06** seçilince önceki sonuç silinir. Yeniden çalıştırın. Bekleyen ödeme ile mevcut işlem referansı çelişir. Akış taslak yazmadan durur. P04’te durum alanı eksiktir. Her iki durumda inceleme önerilir. Gerçek mesaj gönderilmez.
5. **Analist Ajan · Hata provası** kaydını açın. Test yanlış numarayı bilerek ekledi. Uzman geri bildirimi alıp doğru numarayla bir kez daha denedi. Analist ödeme kaydına müdahale etmez.
6. **Belge arama** ekranında “Çantamın fermuarı bozuk geldi.” yazın. **Anlama göre ara** ile RET-04’ü gösterin. [20 soru](arama.md) ve [eski devir karşılaştırması](evaluation.md) farklı ölçümlerdir.

## Zaman kısaysa

[Müşteri videosu](../demo/Musteri_Sohbeti.mp4) ve [tam ajan videosu](../demo/Sistem_Demosu.mp4) ayrı dosyalardır. [Kayıtlı HTML](../demo/Kayitli_Demo.html) model çağırmaz. Ajan testi içindeki kayıtlı RAG ve prompt düğmesi güncel P01 örneğini açar. Talepler, 18 Aralık kısa talimat koşularını gösterir. Ajan testindeki 18 Aralık arşivi ayrı altı deneme, 6 Aralık arşivi ise altı vakanın üçer sürümüdür.

Bir çalışma sürerken seçimi değiştirirseniz eski sonuç yeni vakada görünmez. Sunucu işlemi tamamlayana kadar yeni canlı istek bekleyebilir. Uygulama banka veya mağazaya bağlanmaz. Müşteri onay verdiğinde son mesaj yerel görevli paneline iletilir.


## Canlı görevli provası

1. İki ekranı aynı proje klasöründen açın. Müşteri ekranında “Mağazanız pazar günü açık mı?” diye sorun. Ödeme veya teslimat bilgisi verilmemeli.
2. **Yetkiliye ilet** düğmesine basın. Görevli panelinde **Talepler** bölümünde üstteki canlı mesajı açın. Alttaki altı kayıt ayrı, önceden hazırlanmış örneklerdir.
3. Görevli yanıtına “Hangi şubemizin çalışma saatlerini öğrenmek istiyorsunuz?” yazıp gönderin. Müşteri ekranında **Destek görevlisi** başlığını gösterin.
4. Sunum, 1002 TL örneğinde düzeltme öncesi ve sonrası sonuçları gösterir. Artık açıkça TL, ₺ veya lira olarak yazılan bedel sipariş kodu sayılmıyor. Genel sipariş sahipliği doğrulaması hâlâ gerçek kullanım öncesi yapılacak işlerden biridir.
