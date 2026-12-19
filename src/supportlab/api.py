"""Loopback-only demonstration REST API. All order records are fictional."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import argparse
import json
import re

DATA = Path(__file__).resolve().parents[2] / "data"
ORDER_ID = re.compile(r"DEMO-[0-9]{4}\Z")


def load_orders(path=None):
    payload = json.loads((Path(path) if path else DATA / "orders.json").read_text())
    orders = payload["orders"]
    if len({o["order_id"] for o in orders}) != len(orders):
        raise ValueError("Duplicate order identifier in demonstration fixture")
    return {o["order_id"]: o for o in orders}


def make_server(port=0, orders=None):
    records = load_orders() if orders is None else orders

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_json(self, status, payload):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            route = urlsplit(self.path).path
            if route == "/health":
                return self.send_json(200, {"status": "ok", "data_mode": "fictional_demo"})
            if not route.startswith("/orders/"):
                return self.send_json(404, {"error": "route_not_found"})
            order_id = route[len("/orders/"):]
            if not ORDER_ID.fullmatch(order_id):
                return self.send_json(400, {"error": "invalid_demo_order_id"})
            record = records.get(order_id)
            if record is None:
                return self.send_json(404, {"error": "order_not_found"})
            return self.send_json(200, {"data_mode": "fictional_demo", "order": record})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


@contextmanager
def demo_api(orders=None):
    server = make_server(orders=orders)
    thread = Thread(target=server.serve_forever, args=(0.03,), daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = make_server(port=args.port)
    print(f"Fictional demonstration API: http://127.0.0.1:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
