# Kaya Hoca ile canlı arama provası

## İlk 30 saniye

**Belge arama** sekmesinde “Çantamın fermuarı bozuk geldi.” yazıp **Anlama göre ara** düğmesine bas. RET-04 metnini ve kosinüs benzerliğini göster. Belgede “fermuar” kelimesi geçmiyor.

> Hocam, 20 kısa şirket belgesini birer vektöre dönüştürüp bilgisayarda sakladık. Soruyu da aynı embedding modeliyle sayılara çeviriyoruz. Vektörleri kosinüs benzerliğine göre sıralıyoruz. Burada “bozuk geldi” ifadesi hasarlı ürün kuralını getirdi. Bir ödeme yapılıp yapılmadığını ise işlem kaydından doğruluyoruz.

## Kodda gösterilecek dört yer

1. **Embedding** için [vectors.py](../src/supportlab/vectors.py) içinde build ve embed işlevlerini aç. Her belgenin başlığı, örnek müşteri ifadesi ve metni yerel Ollama üzerinde Qwen3 Embedding 0.6B ile 1.024 sayıya dönüşüyor. Kısa belgelerin her biri tek parça. Örnek ifade yalnız aramaya yardım ediyor. Kanıt olarak modele gitmiyor.
2. **Vector database** için aynı dosyada vec0 tablosunu ve search işlevini göster. SQLite dosyası, sqlite-vec eklentisi ile belge kimliği ve vektörü saklıyor. Sorgu anında yalnızca sorunun vektörü hesaplanıyor. Kosinüs benzerliği iki vektörün yönlerinin yakınlığını ölçüyor. Örneğin 0,63 skoru, cevabın yüzde 63 ihtimalle doğru olduğu anlamına gelmez.
3. **Semantic Search** için [rag.py](../src/supportlab/rag.py#L64-L84) içindeki semantic_search işlevini aç. Kosinüs benzerliği en az 0,50 olan belgelerden en yakın üçü döner. Eşit skorlarda belge kimliği sıralamayı sabit tutar. Uygun belge yoksa sonuç boş kalır. 0,50 prototipte seçtiğimiz eşiktir. Garanti kapsam dışı olduğundan bu sorularda arama başlamaz.
4. **RAG bağlantısı** için [search_policy](../src/supportlab/mcp_server.py#L27-L32) ve [ajan akışını](../src/supportlab/agents.py#L99-L181) aç. Politika uzmanı MCP aracını çağırır. Sipariş uzmanı get_order ile işlem kaydını okur. Koordinatör doğrulanan kanıtları taslak prompt’una ekler. Yanıt modeli Qwen3 8B bu bağlamı kullanır. Denetçi taslağı inceler. Ödeme durumunu son olarak Python kuralı doğrular.

**Ajan testi → Yeni çalışma → P01** üzerinden çalıştır. Sonuç içindeki **RAG ve modele giden prompt** bölümünde evidence alanını göster. Sorgu “iade ürün kontrolü ödeme” olduğunda RET-02, REF-01 ve PAY-01 gelir. Uzman farklı bir sorgu seçerse sonuçlar değişebilir. P01’de kontrol uygun, ödeme bekliyor. P06’da kayıt çelişkili olduğu için sistem erken durabilir. Belge arama sekmesi tek başına ajan çalıştırmaz.

## Neyi ölçtük?

[20 geliştirme sorusunda](arama-sonuclari.txt) hedef belge 16 kez ilk sırada ve 3 kez ikinci sırada bulundu. Toplamda 19 soruda ilk üçte yer aldı. Bu ölçüm belge seçimini değerlendirir. Müşteriye verilen yanıtın doğruluğunu ayrı sorularla incelemek gerekir.

Teslimat itirazı, sipariş iptali ve iade teyidinde doğru belge ikinci geldi. “Gönderimin takibini nasıl yapabilirim?” sorusunda takip belgesi ilk üçte bulunamadı.

## Tekrar çalıştırma

Ollama 127.0.0.1 üzerinde 11435 portunda açıkken proje kökünden çalıştır. iMac’te hazır Python ortamı için scripts/Mac_Kontrol.command dosyasını da kullanabilirsin.

    .venv/bin/python scripts/compare_search.py
    .venv/bin/python scripts/inspect_evidence.py P01

Yeni belge eklerken data/policies içindeki metinle data/policies.json kaydının tutarlı olmasına dikkat et. Belge, örnek ifade veya model değişince dizini yenile.

    .venv/bin/python scripts/index_policies.py

Embedding modeli veya vektör dizini kullanılamazsa sistem bunu bildirir ve belge döndürmez. Modeli, sqlite-vec kurulumunu ve dizini kontrol et. Sipariş kaydı doğrulanabiliyorsa durum bilgisi yine gösterilebilir. 6 ve 18 Aralık deneylerini tarihsel karşılaştırma için koruduk. [Ajan videosu](../demo/Sistem_Demosu.mp4) ile [P01 prompt’u](../presentation/prova.json) aynı semantik arama çalışmasına aittir.

## Sohbette aynı arama

3101’i seçip “İadem ne durumda?” yazın. VS Code’da [örnek çalışmanın](../artifacts/semantic-review/Chat_3101.json) rag.prompt.user alanında ikinci çağrıya giren belgeleri inceleyin. Aday belge sıralamasını denemek için ayrı sunum panelinde Belge arama sekmesini açın. Belge yenilendiğinde önce vektör dizinini güncelleyin. Sonra chat_rag.py içindeki cümle numaralarını kontrol edin ve yalnızca gözden geçirilen metnin UTF-8 SHA-256 özetini data/chat_policy_versions.json içinde yenileyin.
