"""Small development set for the classroom demo. No answer model required."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from supportlab.rag import semantic_search

CASES = [
    ("SHIP-01", "Kargo gecikti, hâlâ getirmediler."),
    ("SHIP-02", "Kargocu teslim etmiş gözüküyor, ben almadım."),
    ("SHIP-03", "Kuryeye yeni konum verebilir miyim?"),
    ("SHIP-04", "Gönderimin takibini nasıl yapabilirim?"),
    ("SHIP-05", "Paketlendi demek yola çıktı demek mi?"),
    ("PAY-01", "Kartımdan düştü, size geçti mi?"),
    ("PAY-02", "Aynı meblağ benden iki kere alınmış."),
    ("PAY-03", "Provizyon yüzünden kart limitim azaldı."),
    ("CXL-01", "Daha hazırlanıyor, vazgeçebilir miyim?"),
    ("RET-01", "Aldığımı kaç gün içinde iade edebilirim?"),
    ("RET-02", "İade ürün kontrolü uygun çıkınca ne olacak?"),
    ("RET-03", "Kutudan kablo çıkmadı."),
    ("RET-04", "Çantamın fermuarı bozuk geldi."),
    ("RET-05", "Mavi istedim, yeşil geldi."),
    ("RET-06", "Geri yolladığım ürünü deponuz aldı mı?"),
    ("REF-01", "İade ödemesinin tamamlandığını nasıl doğrularsınız?"),
    ("REF-02", "İade bitti diyorsunuz ancak bankada gözükmüyor."),
    ("REF-03", "Geri ödeme başarısız, şimdi ne olacak?"),
    ("OPS-01", "Sipariş bilgilerim çelişkili, kiminle görüşeyim?"),
    ("OPS-02", "Kartımın arkasındaki üç rakamı yazayım mı?"),
]

if __name__ == "__main__":
    print("Hedef | Semantik arama sonuçları (sırayla) | Soru")
    top1 = top3 = 0
    for expected, q in CASES:
        r = semantic_search(q)
        if r["mode"] != "semantic":
            sys.exit("Yerel embedding veya dizin kullanılamadı. Ölçüm durduruldu.")
        ids = [d["id"] for d in r["sources"]]
        print(expected, ", ".join(ids) or "—", q, sep=" | ")
        top1 += expected in ids[:1]
        top3 += expected in ids
    print(f"İlk sırada {top1}/{len(CASES)} · İlk üçte {top3}/{len(CASES)}")
