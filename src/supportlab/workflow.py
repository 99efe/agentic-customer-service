"""Four-role deterministic reference workflow; not LLM agents or final RAG."""

from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json
import socket

from .api import DATA, ORDER_ID
from .returns import PaymentRecordError, assess_return


def load_policies(path=None):
    file = Path(path) if path else DATA / "policies.json"
    data = json.loads(file.read_text())
    if data["data_mode"] != "fictional_demo":
        raise ValueError("This baseline accepts only the fictional demonstration policy set")
    return {p["policy_id"]: p for p in data["policies"]}


def fetch_order(base_url, order_id):
    parts = urlsplit(base_url)
    if parts.scheme != "http" or parts.hostname != "127.0.0.1" or parts.path not in ("", "/") or parts.query or parts.fragment or parts.username or parts.password:
        raise ValueError("Only a loopback demonstration API is supported")
    request = Request(base_url.rstrip("/") + "/orders/" + order_id,
                      headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=2) as response:
            payload = json.load(response)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise RuntimeError("order_api_error") from exc
    except (URLError, TimeoutError, socket.timeout, json.JSONDecodeError) as exc:
        raise RuntimeError("order_api_unavailable") from exc
    if payload.get("data_mode") != "fictional_demo" or not isinstance(payload.get("order"), dict):
        raise RuntimeError("order_api_invalid_payload")
    return payload["order"]


def resolve_policy(order, as_of, policies):
    """Explicitly fixed rules form an explainable baseline, not learned behavior."""
    status = order.get("status")
    delivered = order.get("delivered_at")
    if status not in {"processing", "packed", "in_transit", "delivered", "cancelled"}:
        return "OPS-01", "conflicting_order_data", None
    if (status == "delivered") != bool(delivered):
        return "OPS-01", "conflicting_order_data", None
    try:
        placed = date.fromisoformat(order["placed_at"])
        promised = date.fromisoformat(order["promised_delivery"])
        if placed > as_of or promised < placed:
            return "OPS-01", "conflicting_order_data", None
        if status == "delivered":
            delivered_date = date.fromisoformat(delivered)
            if delivered_date > as_of or delivered_date < placed:
                return "OPS-01", "conflicting_order_data", None
            age = (as_of - delivered_date).days
            if "return_case" in order:
                decision, answer, handoff = assess_return(order["return_case"])
                return "RET-02", decision, {"answer_tr": answer, "handoff_required": handoff}
            if not isinstance(order.get("unopened"), bool):
                return "OPS-01", "conflicting_order_data", None
            window = policies["RET-01"]["conditions"]["window_days"]
            if age <= window:
                return "RET-01", "return_request_available", age
            return "RET-01", "return_requires_review", age
        if status in {"processing", "packed"}:
            return "CXL-01", "cancellation_request_available", None
        if status == "cancelled":
            return "REF-01", "refund_status_requires_review", None
        return "SHIP-01", "delivery_requires_review", max(0, (as_of - promised).days)
    except PaymentRecordError as exc:
        return "OPS-01", "conflicting_order_data", str(exc)
    except (KeyError, TypeError, ValueError):
        return "OPS-01", "conflicting_order_data", None


def run_case(message, order_id, api_url, as_of="2026-11-18", policy_path=None):
    today = date.fromisoformat(as_of)
    trace = []
    policies = load_policies(policy_path)

    def record(role, operation, **details):
        trace.append({"step": len(trace) + 1, "role": role,
                      "operation": operation, **details})

    def finish(decision, answer, citations=(), handoff=False, reason=None):
        record("reviewer", "final_review", decision=decision,
               handoff=handoff, grounded_policy_ids=list(citations))
        return {
            "mode": "deterministic_baseline",
            "as_of": as_of, "order_id": order_id,
            "decision": decision, "answer_tr": answer,
            "handoff_required": handoff, "handoff_reason": reason,
            "references": [{"policy_id": k, "title": policies[k]["title"],
                            "quote": policies[k]["text"], "file": policies[k]["document"]}
                           for k in citations],
            "action_taken": "none",
            "trace": trace,
        }

    record("coordinator", "route", requested_work=["order_lookup", "policy_lookup", "review"],
           input_message=message)
    if not order_id:
        return finish("need_order_id", "Sipariş durumunu ve uygun işlemi kontrol edebilmem için DEMO biçimindeki sipariş numaranı paylaşır mısın?")
    if not ORDER_ID.fullmatch(order_id):
        return finish("invalid_order_id", "Bu örnekte sipariş numarası DEMO-1001 biçiminde olmalı.")
    # The first slice handles this stated task. Unsupported questions are not
    # answered by blindly attaching an unrelated order policy.
    # Unicode case folding turns Turkish capital İ into i + combining dot.
    normalized = message.casefold().replace("\u0307", "")
    supported = any(word in normalized for word in (
        "sipariş", "siparis", "kargo", "iade", "iptal", "teslim", "gecik", "order", "return", "cancel", "refund", "delivery", "shipping"))
    if not supported:
        record("knowledge", "unsupported_topic", policy_id="OPS-01")
        return finish("unsupported_question", "Bu ilk örnek akış sipariş, teslimat, iptal ve iade sorularını kapsıyor. Bu soru için destek görevlisine devir gerekiyor.", ["OPS-01"], True, "unsupported_question")

    record("operations", "GET /orders/{order_id}", order_id=order_id,
           transport="direct_http_baseline", mcp_used=False)
    try:
        order = fetch_order(api_url, order_id)
    except RuntimeError:
        return finish("api_unavailable", "Sipariş sistemi şu anda doğrulanamadı. Durum veya iade sonucu uydurmadan destek görevlisine devredilmeli.", ["OPS-01"], True, "api_unavailable")
    if order is None:
        return finish("order_not_found", "Bu sipariş numarası örnek sistemde bulunamadı. Numarayı kontrol edelim; destek görevlisine devir gerekiyor.", ["OPS-01"], True, "order_not_found")
    if order.get("order_id") != order_id:
        return finish("conflicting_order_data", "Sipariş yanıtındaki bilgiler çelişiyor. Otomatik işlem yapılmadan destek görevlisi incelemeli.", ["OPS-01"], True, "conflicting_order_data")

    policy_id, decision, value = resolve_policy(order, today, policies)
    record("knowledge", "structured_policy_lookup", policy_id=policy_id,
           retrieval="fixed_rule_baseline", rag_used=False)
    if decision == "conflicting_order_data":
        return finish(decision, value or "Sipariş kaydını doğrulayamadım. Destek görevlisinin kaydı incelemesi gerekiyor.", [policy_id], True, decision)
    if policy_id == "RET-02":
        return finish(decision, value["answer_tr"], [policy_id], value["handoff_required"],
                      decision if value["handoff_required"] else None)
    if decision == "delivery_requires_review":
        delay = f"Taahhüt edilen teslim tarihi {value} gün geçmiş. " if value else "Taahhüt edilen teslim tarihi henüz geçmemiş. "
        return finish(decision, delay + "Sipariş kargoda ve henüz teslim edilmemiş. Teslim sonrası iade süresi bu sipariş için başlamadı. Kargo incelemesi ve iptal talebi destek görevlisince değerlendirilebilir; iptal veya ücret iadesi onaylanmış değildir.", [policy_id], True, "shipment_or_cancellation_review")
    if decision == "return_request_available":
        return finish(decision, f"Sipariş {value} gün önce teslim edilmiş. Örnek şirket politikasına göre iade talebi oluşturulabilir; ürünün açılmış olması tek başına engel değildir. Ürün geri geldiğinde görevli kontrolü gerekir. Bu yanıt iade onayı veya para transferi değildir.", [policy_id])
    if decision == "return_requires_review":
        return finish(decision, f"Teslimin üzerinden {value} gün geçmiş. Süre veya ürün durumu standart örnek koşulları sağlamadığı için destek görevlisi incelemeli. Bu bilgi otomatik ret kararı değildir.", [policy_id], True, "return_exception_review")
    if decision == "cancellation_request_available":
        return finish(decision, "Sipariş henüz kargoya verilmemiş. Örnek şirket politikasına göre iptal talebi oluşturulabilir; bu akış siparişi iptal etmedi.", [policy_id])
    return finish(decision, "Sipariş iptal edilmiş görünüyor. Bu örnek sipariş API’si ödeme hareketi vermediği için ücret iadesinin yapıldığını söyleyemeyiz; ödeme durumu destek görevlisince kontrol edilmeli.", [policy_id], True, "refund_not_verified")
