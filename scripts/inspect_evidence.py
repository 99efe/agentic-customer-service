"""Re-run the actual retrieval and order lookup without calling the answer generator."""
import argparse
import asyncio
import json
from importlib.util import find_spec
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_presentation import ROOT, load_archive, demo_api, fetch_order, assess_return, PaymentRecordError
from supportlab.rag import retrieve
from supportlab.feedback import select_examples

async def via_mcp(url, order_id, query):
    from supportlab.mcp_client import connect, call
    async with connect(url) as client:
        order = await call(client, "get_order", order_id=order_id)
        docs = (await call(client, "search_policy", query=query))["sources"]
        return order, docs

def inspect(case, query, direct=False):
    order_id = case["order"]["order_id"]
    with demo_api(orders={order_id: case["order"]}) as url:
        if not direct and find_spec("mcp"):
            print("MCP · stdio → get_order + search_policy")
            order, docs = asyncio.run(via_mcp(url, order_id, query))
        else:
            print("Doğrudan Python · yerel HTTP API + retrieve() · MCP kapalı")
            order, docs = fetch_order(url, order_id), retrieve(query)
    print("1. Sipariş", order_id, json.dumps(order["return_case"], ensure_ascii=False))
    print("2. Sorgu", query)
    for d in docs:
        print(d["id"], "· Semantik arama · kosinüs", round(d["cosine"], 5))
    if docs:
        print("İlk belge\n", docs[0]["text"])
    else:
        print("Eşleşen politika yok.")
    evidence = {d["id"]:d for d in docs}
    try:
        _, text, handoff = assess_return(order["return_case"])
    except PaymentRecordError as error:
        text, handoff = str(error), True
        print("3. Kayıt doğrulanamadığı için örnek seçimi durdu.")
    else:
        examples = select_examples(case["question"], order, evidence) if "RET-02" in evidence else []
        print("3. Bu vaka ve kanıtlarla eşleşen onaylı örnekler", [e["id"] for e in examples])
        if examples:
            changed = {k:{**v, "text":v["text"]+" (yeni sürüm)"} for k,v in evidence.items()}
            print("Aynı belgelerin içeriği değişse eski örnek kullanılır mı?", bool(select_examples(case["question"], order, changed)))
    print("4. Python kuralı", text, "| Görevliye devir", handoff)
    print("Bu bir bileşen testi. Yalnız yerel arama. Yanıt modeli çağrılmadı, mesaj gönderilmedi, ödeme yapılmadı.")
    return docs, handoff

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=sorted(load_archive()[0]), nargs="?", default="P01")
    parser.add_argument("--query", default="iade ürün kontrolü ödeme politikası")
    parser.add_argument("--direct", action="store_true")
    args = parser.parse_args()
    inspect(load_archive()[0][args.case], args.query, args.direct)
