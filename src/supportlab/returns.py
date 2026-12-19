"""Read staff inspection and fictional payment records; never move money."""


class PaymentRecordError(ValueError):
    """A payment record problem with wording suitable for the customer."""


def assess_return(record):
    if not isinstance(record, dict):
        raise ValueError("İade kaydı gerekli.")
    stage = record.get("stage")
    inspection = record.get("inspection")
    inspector = record.get("inspector")
    payment = record.get("payment")
    review = " Ödemenin tamamlanıp tamamlanmadığını doğrulayamıyorum. Destek görevlisinin kaydı incelemesi gerekiyor."
    if payment is None or (isinstance(payment, dict) and payment.get("status") in (None, "")):
        raise PaymentRecordError("İade ödemenizin durum bilgisi kayıtta eksik." + review)
    if not isinstance(payment, dict):
        raise PaymentRecordError("İade ödeme kaydı okunabilir durumda değil." + review)
    status = payment.get("status")
    reference = payment.get("reference")
    if status not in ("not_started", "pending", "succeeded", "failed"):
        raise PaymentRecordError("Kayıttaki iade ödeme durumu tanınmıyor." + review)
    if stage not in {"requested", "received", "inspected"}:
        raise ValueError("İade aşaması geçersiz.")
    if status != "succeeded" and reference:
        message = ("Kayıtta ödeme beklemede görünüyor ama tamamlanmış bir işleme ait referans da var."
                   if status == "pending"
                   else "Kayıttaki ödeme durumu ile tamamlanmış işlem referansı birbiriyle çelişiyor.")
        raise PaymentRecordError(message + review)
    if stage != "inspected":
        if inspection is not None or inspector is not None or status != "not_started":
            raise ValueError("Ürün kontrolünden önce onay veya ödeme olamaz.")
        if stage == "requested":
            return "awaiting_return", "İade talebi kayıtlı; ürünün geri gelmesi bekleniyor. Ürün kontrolü ve ücret iadesi henüz yapılmadı.", False
        return "awaiting_inspection", "Ürün geri gelmiş; görevlinin ürün kontrolü bekleniyor. Ücret iadesi henüz yapılmadı.", True
    if inspection not in {"passed", "needs_review"} or not isinstance(inspector, str) or not inspector.strip():
        raise ValueError("Görevlinin kontrol sonucu ve adı gerekli.")
    if inspection == "needs_review":
        reason = record.get("reason")
        if status != "not_started" or not isinstance(reason, str) or not reason.strip():
            raise ValueError("Sorunlu üründe gerekçe gerekli; ödeme başlatılamaz.")
        return "return_needs_review", f"Görevli incelemesi gerekli. Kayıtlı gerekçe: {reason}. Bu, otomatik ret veya müşterinin hatalı olduğu kararı değildir. Ücret iadesi başlatılmadı.", True
    if status == "succeeded":
        if not reference:
            raise PaymentRecordError("Kayıtta ödeme tamamlandı görünüyor ama işlem referansı eksik." + review)
        if not isinstance(reference, str) or not reference.startswith("DEMO-REF-") or len(reference) <= 9:
            raise PaymentRecordError("Kayıtta ödeme tamamlandı görünüyor ama işlem referansı geçersiz." + review)
        return "refund_verified", f"Ürün kontrolü uygun. Kurgu ödeme kaydı ücret iadesinin tamamlandığını doğruluyor; işlem referansı: {reference}.", False
    if status == "failed":
        return "refund_payment_review", "Ürün kontrolü uygun, ancak kurgu ödeme işlemi başarısız. Ücret iadesi tamamlanmadı; görevli ödeme durumunu incelemeli.", True
    if status == "pending":
        return "refund_pending", "Ürün kontrolü uygun. Ücret iadesi kurgu ödeme sisteminde bekliyor; henüz tamamlanmadı.", False
    return "refund_ready", "Ürün kontrolü uygun; ücret iadesi aşamasına geçilebilir. Ödeme henüz başlatılmadı.", False


def refund_status(record):
    """One decision for the inbox, instant preview and reviewed reply."""
    try:
        return assess_return(record)
    except PaymentRecordError as error:
        return "refund_record_issue", str(error), True
