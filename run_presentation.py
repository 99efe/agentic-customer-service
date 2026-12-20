"""Local classroom demo. Uses the existing agents, with Ollama as the model."""
import argparse
import asyncio
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
import json
from pathlib import Path
from statistics import median
import sys
from threading import Lock
from time import perf_counter
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from supportlab.api import demo_api
from supportlab import customer, handoff
from supportlab.feedback import MEMORY
from supportlab.local_llm import ask_json
from supportlab.rag import semantic_search, payment_question
from supportlab.returns import PaymentRecordError, assess_return, refund_status
from supportlab.workflow import fetch_order

MODEL = "qwen3:8b"
MODEL_PORT = 11435
ARCHIVES = ("comparison-2026-12-06-p01", "comparison-followup-2026-12-06")
MODES = ("single_agent", "memory_off", "memory_on")
TITLES = {
    "P01": "Ödeme bekleniyor", "P02": "Ödeme başarısız",
    "P03": "Ödeme tamamlandı", "P04": "Ödeme bilgisi eksik",
    "P05": "Üründe eksik parça", "P06": "Ödeme kaydı çelişkili",
}
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/demo.css": ("demo.css", "text/css; charset=utf-8"),
    "/desk.js": ("desk.js", "text/javascript; charset=utf-8"),
    "/demo.js": ("demo.js", "text/javascript; charset=utf-8"),
}
MODEL_LOCK = Lock()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_archive():
    cases, recordings, groups = {}, {}, []
    for name in ARCHIVES:
        directory = ROOT / "artifacts" / name
        report = read_json(directory / "results.json")
        fixtures = {case["id"]: case for case in read_json(directory / "frozen_cases.json")["cases"]}
        memory = read_json(directory / "frozen_memory.json")["examples"]
        rows = []
        for run_row in report["runs"]:
            if run_row["status"] != "completed":
                continue
            case_id, mode = run_row["case"], run_row["mode"]
            case = cases[case_id] = fixtures[case_id]
            result = read_json(directory / run_row["file"])
            row = {
                "case": case_id, "mode": mode, "seconds": run_row["seconds"],
                "handoff_required": result["handoff_required"],
                "matched_rule": result["handoff_required"] == case["reference"]["handoff_required"],
                "model_calls": run_row["model_calls"],
                "memory_matches": len(result["feedback_example_ids"]),
                "guard": not result.get("source_ids"),
            }
            rows.append(row)
            recordings[(case_id, mode)] = display_result(
                result, run_row["seconds"], memory, label="6 Aralık · Kayıtlı deney",
                model_name=report["model_settings"]["model"], mode=mode)
        groups.append({"cases": sorted({row["case"] for row in rows}), "rows": rows, "modes": [
            {"mode": mode, "count": len(selected),
             "matches": sum(row["matched_rule"] for row in selected),
             "median_seconds": round(median(row["seconds"] for row in selected), 2),
             "median_model_calls": median(row["model_calls"] for row in selected),
             "memory_matches": sum(row["memory_matches"] for row in selected)}
            for mode in MODES if (selected := [row for row in rows if row["mode"] == mode])
        ]})
    return cases, recordings, groups


def display_result(result, seconds, memory, *, label, model_name, mode):
    """Expose the trace and evidence used in the reply, without credentials or model internals."""
    evidence = result["evidence"]
    return {
        "label": label, "model": model_name, "mode": mode, "seconds": round(seconds, 2),
        "question": result["question"], "answer": result["answer_tr"],
        "order_id": result["order_id"],
        "handoff": result["handoff_required"], "draft": result.get("handoff_draft"),
        "record_guard": result.get("record_guard", False),
        "sources": [{"id": source_id, "value": value, "cited": source_id in result["source_ids"]}
                    for source_id, value in evidence.items()],
        "trace": result.get("trace", []), "model_calls": len(result["model_calls"]),
        "memory": [{"id": example["id"], "answer": example["corrected_answer_tr"]}
                   for example in memory if example["id"] in result["feedback_example_ids"]],
        "memory_checked": mode == "memory_on" and any(
            step["operation"] == "retrieve_reviewed_examples" for step in result.get("trace", [])),
    }


def model_available(name):
    try:
        with urlopen(f"http://127.0.0.1:{MODEL_PORT}/api/tags", timeout=1) as response:
            return any(item.get("name") == name for item in json.load(response)["models"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, URLError):
        return False


def local_available():
    return find_spec("mcp") is not None and model_available(MODEL)


def local_model(instructions, context, schema, *, label, prompts=None, progress=None):
    if progress is not None:
        progress["phase"] = label
    instructions += "\n" + SHORT_PROMPTS[label]
    if label == "knowledge":
        instructions += ("\nPolitika alt görevi için aracı çağır. Sipariş kaydı şirket politikasının "
                         "yerini tutmaz. İade sorusunda sorgu iade, ürün kontrolü ve ödeme sözcüklerini içersin.")
    if label == "reviewer":
        instructions += ("\nBaşarısız ve bekleyen ödemede tamamlanmış işlem referansı zaten beklenmez. "
                         "Buna eksik kayıt deme. Başarısız ödeme incelemeye gider, tutarlı bekleme kaydı gitmez.")
    # Capture the exact draft messages for this request only. Never log or persist user input.
    if label == "coordinator_draft" and prompts is not None:
        prompts.update(system=instructions, user=context)
    return ask_json(instructions, context, schema, model=MODEL, port=MODEL_PORT)


def check_return_reply(result, order):
    """Use the verified record for refund status wording, even after model approval."""
    if not payment_question(result["question"]):
        return result
    decision, safe_answer, handoff = refund_status(order["return_case"])
    order_source = "ORDER:" + order["order_id"]
    # Correct citations and a correct handoff flag cannot validate a payment claim.
    # Keep the model draft for inspection, but use the record for the final status.
    import re
    citations = re.findall(r"\[([A-Z]+-\d+)\]", result["answer_tr"])
    bad_source = any(key not in result["evidence"] or key not in result["source_ids"] for key in citations)
    rule = {"operation": "return_rule", "role": "record_guard", "decision": decision,
            "bad_source": bad_source, "verified_text": True}
    evidence = {**result["evidence"], order_source: order}
    return {**result, "answer_tr": safe_answer, "handoff_required": handoff,
            "source_ids": [order_source], "evidence": evidence, "handoff_draft": None,
            "record_guard": True, "trace": [*result["trace"], rule]}


def run_local(case, question, enable_memory, progress=None):
    from supportlab.agents import run
    from supportlab.analyst import Analyst

    analyst = Analyst()
    if progress is not None:
        progress["events"] = analyst.events

    start = perf_counter()
    prompts = {}
    order = case["order"]
    order_id = order["order_id"]
    with demo_api(orders={order_id: order}) as api_url:
        result = asyncio.run(run(question, order_id, api_url, case["as_of"],
                                 feedback_path=MEMORY if enable_memory else None, analyst=analyst,
                                 model=partial(local_model, prompts=prompts, progress=progress)))
        result = check_return_reply(result, fetch_order(api_url, order_id))
    view = display_result(result, perf_counter() - start, read_json(MEMORY)["examples"],
                          label="Yeni yerel çalışma", model_name=MODEL,
                          mode="memory_on" if enable_memory else "memory_off")
    view["events"] = analyst.events
    view["draft_prompt"] = prompts or None
    view["durations"] = [{"role": call["role"], "seconds": call.get("total_seconds")}
                         for call in result["model_calls"]]
    return view


def rehearsal(case_id):
    # Only fixed classroom cases may be opened. No dynamic file names from the browser.
    if case_id not in TITLES:
        raise ValueError("Bilinmeyen vaka")
    return read_json(ROOT / "artifacts" / "rehearsal-2026-12-18" / (case_id + ".json"))


SHOP = {
    "/": ("customer.html", "text/html; charset=utf-8"),
    "/customer.css": ("customer.css", "text/css; charset=utf-8"),
    "/customer.js": ("customer.js", "text/javascript; charset=utf-8"),
}


def make_server(port, *, staff=False):
    cases, recordings, groups = load_archive()

    orders = customer.fixtures(cases)
    progress = {}  # One active model run per server. Never store the question here.

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_body(self, status, raw, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            try:
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError):
                pass  # The presenter changed cases or closed the tab.

        def send_json(self, status, payload):
            self.send_body(status, json.dumps(payload, ensure_ascii=False).encode(),
                           "application/json; charset=utf-8")

        def valid_host(self):
            return self.headers.get("Host") in {
                f"localhost:{self.server.server_port}", f"127.0.0.1:{self.server.server_port}"}

        def do_GET(self):
            if not self.valid_host():
                return self.send_json(403, {"error": "Geçersiz adres."})
            path = urlsplit(self.path)
            files = STATIC if staff else SHOP
            if path.path in files:
                filename, content_type = files[path.path]
                return self.send_body(200, (ROOT / "presentation" / filename).read_bytes(), content_type)
            if path.path == "/health":
                return self.send_json(200, {"service": "desk-v6" if staff else "shop-v6"})
            if not staff:
                if path.path == "/api/products":
                    return self.send_json(200, {"products": customer.PRODUCTS, "ready": model_available(customer.MODEL)})
                return self.send_json(404, {"error": "Sayfa bulunamadı."})
            if path.path == "/api/requests":
                return self.transfer("list", {})
            if path.path == "/api/phase":
                token = parse_qs(path.query).get("run", [""])[0]
                current = progress.copy()
                phase = current.get("phase") if token and current.get("run") == token else None
                state = {"phase": phase}
                events = list(current.get("events", []))
                if phase and len(events) >= 2 and events[-2]["status"] == "feedback" and events[-2]["target"] == phase:
                    state["feedback"] = events[-2]["message"]
                return self.send_json(200, state)
            if path.path == "/api/analyst":
                try:
                    return self.send_json(200, read_json(ROOT / "presentation/analyst.json"))
                except (OSError, ValueError):
                    return self.send_json(503, {"error": "Analist kaydı açılamadı."})
            if path.path == "/api/search-version":
                return self.send_json(200, {"engine": "sqlite-vec", "mode": "semantic", "demo": "desk-v6"})
            if path.path == "/api/status":
                return self.send_json(200, {"local_available": local_available()})
            if path.path == "/api/inbox":
                try:
                    return self.send_json(200, inbox(cases))
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    return self.send_json(503, {"error": "Talep kayıtları doğrulanamadı. Ajan testi kullanılabilir."})
            if path.path == "/api/demo":
                return self.send_json(200, {
                    "cases": [{"id": case_id, "title": TITLES[case_id], "question": case["question"],
                               "order": {k: v for k, v in case["order"].items() if k != "fixture_kind"}}
                              for case_id, case in sorted(cases.items())],
                    "groups": groups, "local_available": local_available(),
                })
            if path.path == "/api/prova" and (ROOT / "presentation" / "prova.json").exists():
                return self.send_json(200, read_json(ROOT / "presentation" / "prova.json"))
            if path.path == "/api/rehearsal":
                case_id = parse_qs(path.query).get("case", [""])[0]
                if case_id in cases:
                    try:
                        return self.send_json(200, rehearsal(case_id))
                    except (OSError, ValueError):
                        return self.send_json(503, {"error": "Bu kayıt okunamadı. Diğer kayıtlara geçebilirsiniz."})
            if path.path == "/api/recorded":
                query = parse_qs(path.query)
                key = (query.get("case", [""])[0], query.get("mode", [""])[0])
                if key in recordings:
                    return self.send_json(200, recordings[key])
            self.send_json(404, {"error": "Demo kaydı bulunamadı."})

        def transfer(self, action, body):
            try:
                return self.send_json(200, handoff.exchange(action, body, customer.PRODUCTS))
            except (AttributeError, TypeError, KeyError, ValueError):
                return self.send_json(400, {"error": "Talep bilgilerini kontrol edin."})
            except (OSError, handoff.sqlite3.Error):
                return self.send_json(503, {"error": "Destek ekranına şu an ulaşılamıyor."})

        def do_POST(self):
            if (not self.valid_host() or
                    self.headers.get("Origin") != "http://" + self.headers.get("Host", "")):
                return self.send_json(403, {"error": "İsteğiniz doğrulanamadı."})
            allowed = {"/api/run", "/api/quick", "/api/search"} if staff else {"/api/chat"}
            routes = ({"/api/reply": "reply"} if staff else {
                "/api/handoff": "create", "/api/handoff/status": "status", "/api/handoff/close": "close"})
            if self.path not in allowed and self.path not in routes:
                return self.send_json(404, {"error": "İşlem bulunamadı."})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if self.headers.get_content_type() != "application/json" or not 0 < size <= 4096:
                    raise ValueError()
                payload = json.loads(self.rfile.read(size))
                if self.path in routes:
                    return self.transfer(routes[self.path], payload)
                if self.path == "/api/chat":
                    message, code = payload["message"].strip(), payload.get("code", "")
                    if not 0 < len(message) <= 400 or not isinstance(code, str):
                        return self.send_json(400, {"error": "1–400 karakterlik bir soru yazın."})
                    if not MODEL_LOCK.acquire(blocking=False):
                        return self.send_json(409, {"error": "Lütfen birkaç saniye sonra tekrar deneyin."})
                    try:
                        result = customer.chat(message, code, orders)
                        return self.send_json(200, customer.public_reply(result))
                    except (RuntimeError, OSError, ValueError, KeyError, TypeError, AttributeError):
                        return self.send_json(503, {"error": "Siparişinizi şu anda kontrol edemiyorum. Lütfen tekrar deneyin."})
                    finally:
                        MODEL_LOCK.release()
                if self.path == "/api/search":
                    question = payload["question"].strip()
                    if not 0 < len(question) <= 500:
                        raise ValueError()
                    try:
                        return self.send_json(200, semantic_search(question))
                    except (ValueError, OSError, KeyError, IndexError):
                        return self.send_json(503, {"error": "Şirket belgeleri doğrulanamadı."})
                case = cases[payload["case"]]
                question = payload["question"].strip()
                enable_memory = payload["memory"]
                if not 0 < len(question) <= 500 or type(enable_memory) is not bool:
                    raise ValueError()
            except (ValueError, TypeError, AttributeError, KeyError):
                if not staff:
                    return self.send_json(400, {"error": "Lütfen geçerli bir mesaj yazın."})
                return self.send_json(400, {"error": "Kurgu siparişi ve 1–500 karakterlik bir soru seçin."})
            import re
            from supportlab.order_codes import NON_ORDER
            numbers = re.findall(r"\bDEMO[\s‐‑–—-]*(?:REF[\s‐‑–—-]*)?(\d+)|(?<![\w-])(31\d{2})\b", NON_ORDER.sub(" ", question), flags=re.I)
            numbers = [prefixed or bare for prefixed, bare in numbers]
            if any("DEMO-" + number != case["order"]["order_id"] for number in numbers):
                return self.send_json(400, {"error": "Sorudaki sipariş numarası seçili vakayla eşleşmiyor. Senaryoyu kontrol edin."})
            if self.path == "/api/quick":
                # A snapshot of the selected fictional order, never an LLM answer.
                if not payment_question(question):
                    return self.send_json(200, None)
                order = case["order"]
                try:
                    _, answer, handoff = refund_status(order["return_case"])
                except (KeyError, ValueError):
                    return self.send_json(422, {"error": "Sipariş durumu doğrulanamadı."})
                return self.send_json(200, {"order_id": order["order_id"], "answer": answer, "run": payload.get("run"),
                                            "handoff": handoff, "case": payload["case"]})
            if not local_available():
                return self.send_json(503, {"error": "Yerel model kapalı. Kayıtlı deneyleri açabilirsiniz."})
            if not MODEL_LOCK.acquire(blocking=False):
                return self.send_json(409, {"error": "Yerel model başka bir soruyu işliyor. Bitince tekrar deneyin."})
            try:
                progress["run"] = payload.get("run")
                result = run_local(case, question, enable_memory, progress)
            except (RuntimeError, ValueError) as error:
                return self.send_json(422, {"error": str(error), "events": progress.get("events", [])})
            except Exception:
                # MCP may wrap a local tool failure in an ExceptionGroup.
                return self.send_json(503, {"events": progress.get("events", []), "error": "Yerel ajan çalışması tamamlanamadı. Model ve MCP bağlantısını kontrol edin."})
            finally:
                progress.clear()
                MODEL_LOCK.release()
            return self.send_json(200, result)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def inbox(cases):
    """Replay a fixed batch only if each reply still matches its source and current rule."""
    rows = []
    for key, case in sorted(cases.items()):
        row = read_json(ROOT / "artifacts" / "short-prompts-2026-12-18" / (key + ".json"))
        order = case["order"]
        record = order["return_case"]
        decision, reply, handoff = refund_status(record)
        if decision == "refund_record_issue":
            decision = "conflict" if record["payment"].get("status") else "missing"
        sources = [s["value"] for s in row["sources"] if s["id"] == "ORDER:" + order["order_id"] and s["cited"]]
        if (sources != [order] or row["order_id"] != order["order_id"] or row["question"] != case["question"]
                or row["answer"] != reply or row["handoff"] is not handoff or not row["record_guard"]):
            raise ValueError("Kayıt ve güncel kural uyuşmuyor.")
        rows.append(dict(row, id=key, title=TITLES[key], decision=decision))
    return rows


SHORT_PROMPTS = {
    "coordinator_plan": "reason en fazla 3 kelime. Her instruction en fazla 3 kelime. Görev varsa clarification boş kalsın.",
    "orders": "note alanı boş kalsın. Yalnız aracın gereken girdisini ver.",
    "knowledge": "note alanı boş kalsın. Sorgu en fazla 6 kelime olsun.",
    "coordinator_draft": "Müşteriye en fazla iki kısa Türkçe cümle yaz. Teknik alanları ve durum kodlarını yazma.",
    "reviewer": "Yalnız istenen alanları doldur. Sorun varsa issue alanına en fazla 5 kelime yaz.",
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staff", action="store_true", help="Open the separate local presentation panel")
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    with make_server(args.port or (8720 if args.staff else 8712), staff=args.staff) as server:
        print(f"Agentic Customer Service · http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
