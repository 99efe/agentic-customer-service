"""A per-request, rule-based agent. Its only input is the operational event log."""
from time import monotonic

# Only these faults can be repaired by calling the same role again.
GUIDANCE = {
    "plan": "Görev planı geçersiz. Yalnız izinli uzmanları, her birini en fazla bir kez seç.",
    "pair": "İade ve ödeme sorusunda orders ile knowledge birlikte gerekli. İki görevi de ekle.",
    "tool": "Araç veya girdi eksik. Yalnız sana verilen aracın geçerli girdisini seç.",
    "order_id": "Sipariş numarası uyuşmadı. Yalnız shared.order_id değerini kullan.",
    "query": "Arama ifadesi boş veya geçersiz. Görevle ilgili kısa bir sorgu oluştur.",
    "sources": "Yanıt biçimi veya kaynaklar geçersiz. Yalnız mevcut kanıt kimliklerini kullan.",
    "review": "Denetim kararı eksik. approved ve issue alanlarını kontrol et.",
}


class Analyst:
    def __init__(self):
        self.started = monotonic()
        self.events = []
        self.request = None

    def record(self, role, status, code="", **extra):
        self.events.append(dict(role=role, status=status, code=code,
                                ms=round((monotonic() - self.started) * 1000), **extra))

    def react(self):
        event = self.events[-1]
        target, code = event["role"], event["code"]
        if event["status"] == "failed":
            if code in GUIDANCE and self.request is None:
                self.record("analyst", "feedback", code, target=target, message=GUIDANCE[code])
                self.request = self.events[-1]
                return self.request
            self.record("analyst", "stopped", code, target=target)
        elif (event["status"] == "passed" and self.request
              and self.request["target"] == target):
            self.record("analyst", "resolved", self.request["code"], target=target)
