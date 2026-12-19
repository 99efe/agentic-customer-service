"""Build a self-contained, read-only browser demo from classroom recordings."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_presentation as app


def render():
    cases, recordings, groups = app.load_archive()
    data = {
        "/api/inbox": app.inbox(cases),
        "/api/demo": {
            "cases": [{"id": k, "title": app.TITLES[k], "question": v["question"], "order": v["order"]}
                      for k, v in sorted(cases.items())],
            "groups": groups, "local_available": False,
        },
        "/api/analyst": app.read_json(ROOT / "presentation/analyst.json"),
        "/api/prova": app.read_json(ROOT / "presentation/prova.json"),
    }
    for case in cases:
        data[f"/api/rehearsal?case={case}"] = app.rehearsal(case)
    for (case, mode), record in recordings.items():
        data[f"/api/recorded?case={case}&mode={mode}"] = record
    ui = ROOT / "presentation"
    js = (ui / "demo.js").read_text()
    archive = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    js = (js[:js.index("async function request")] + "const archive=" + archive +
          ";\nasync function request(path){return archive[path]}\n" + js[js.index("function setStatus"):])
    page = (ui / "index.html").read_text()
    page = page.replace('<link rel="stylesheet" href="/demo.css">', "<style>" + (ui / "demo.css").read_text() + "</style>")
    page = page.replace('  <script src="/demo.js" defer></script>', "")
    page = page.replace('  <script src="/desk.js" defer></script>', "")
    page = page.replace('  <script src="/customer.js" defer></script>', "")
    js += "\n" + (ui / "desk.js").read_text()
    page = page.replace("SENG360 · Part 2", "Çevrim dışı · Kayıtlı sonuçlar")
    return page.replace("</body>", "<script>" + js + "</script></body>")


if __name__ == "__main__":
    (ROOT / "demo/Kayitli_Demo.html").write_text(render(), encoding="utf-8")
