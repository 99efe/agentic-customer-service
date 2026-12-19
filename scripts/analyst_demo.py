"""Reproduce a controlled P01 fault locally with Ollama. Print only event metadata."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_presentation as app


def demo():
    case = app.load_archive()[0]["P01"]
    model = app.local_model
    attempts = 0

    def inject_once(*args, **kwargs):
        nonlocal attempts
        reply, meta = model(*args, **kwargs)
        if kwargs["label"] == "orders":
            attempts += 1
            if attempts == 1:
                # Corrupt the output AFTER the first call, before any tool can run.
                reply = {**reply, "use_tool": True, "arguments": {"order_id": "DEMO-3106"}}
        return reply, meta

    with patch.object(app, "local_model", inject_once):
        result = app.run_local(case, case["question"], True)
    lookups = [s["arguments"]["order_id"] for s in result["trace"] if s.get("tool") == "get_order"]
    if attempts != 2 or lookups != ["DEMO-3101"] or not any(
        e["status"] == "resolved" and e["code"] == "order_id" for e in result["events"]
    ):
        raise RuntimeError("Hata provası doğrulanamadı.")
    return {"case": "P01", "controlled": True, "model": result["model"],
            "lookups": lookups, "events": result["events"]}


if __name__ == "__main__":
    print(json.dumps(demo(), ensure_ascii=False, indent=2))
