"""Run a separate fictional example in the terminal. No customer conversations are logged."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_presentation as app

if __name__ == "__main__":
    code, question = sys.argv[1:] or ("3101", "İadem ne durumda?")
    orders = app.customer.fixtures(app.load_archive()[0])
    result = app.customer.chat(question, code, orders)
    trace = result.get("rag", {})
    print(json.dumps({
        "example": "Ayrı bir yerel test çalışması",
        "customer": app.customer.public_reply(result),
        "verified": result.get("verified"),
        "model": result.get("model"),
        "rag": trace,
        "seconds": result.get("seconds"),
    }, ensure_ascii=False, indent=2))
