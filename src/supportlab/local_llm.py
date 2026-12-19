"""One local Ollama request. No account, API key, or cloud endpoint."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def ask_json(instructions, context, schema, *, model="qwen3:8b", think=False, port=11434, timeout=180):
    """Call the local model with a role-specific output schema."""
    payload = {"model": model, "messages": [
        {"role": "system", "content": instructions},
        {"role": "user", "content": context}],
        "format": schema, "stream": False, "think": think,
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 3000}}
    request = Request(f"http://127.0.0.1:{port}/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Yerel model hatası (HTTP {exc.code}); otomatik tekrar yapılmadı.") from None
    except (URLError, TimeoutError, json.JSONDecodeError):
        raise RuntimeError("Yerel model bağlantısı doğrulanamadı; önce yerel model sunucusunu aç.") from None
    if not isinstance(result, dict) or result.get("done") is not True or result.get("done_reason") != "stop":
        raise RuntimeError("Yerel model yanıtı tamamlanmadı; insan incelemesi gerekli.")
    try:
        answer = json.loads(result["message"]["content"])
    except (KeyError, TypeError, json.JSONDecodeError):
        raise RuntimeError("Yerel modelin JSON yanıtı okunamadı; insan incelemesi gerekli.") from None
    return answer, {"provider": "ollama_local", "model": model, "live_call": True,
                    "usage": {"input_tokens": result.get("prompt_eval_count"), "output_tokens": result.get("eval_count")},
                    "total_seconds": round(result.get("total_duration", 0) / 1e9, 3)}
