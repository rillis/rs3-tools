"""Servidor da calculadora de rituais: entrega a página, guarda o estado e mantém os preços do GE."""
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
DATA = os.environ.get("DATA_DIR", "/data")
STATE = os.path.join(DATA, "state.json")
PRICES = os.path.join(DATA, "prices.json")
PRICE_URL = "https://api.weirdgloop.org/exchange/history/rs/latest"
REFRESH = int(os.environ.get("PRICE_REFRESH_HOURS", "6")) * 3600
MAX_BODY = 2 * 1024 * 1024
TZ = ZoneInfo("America/Sao_Paulo")

# itens negociáveis no GE (os da Soul Supplies e os sem GE ficam de fora)
ITEMS = [
    "Lesser necroplasm", "Greater necroplasm", "Powerful necroplasm",
    "Regular ghostly ink", "Greater ghostly ink", "Powerful ghostly ink",
    "Ectoplasm", "Vial of water", "Ashes", "Pure essence", "Impure essence",
    "Bones", "Big bones", "Baby dragon bones", "Wyvern bones", "Broken memento", "Fragile memento",
    "Dragon bones", "Dagannoth bones", "Airut bones", "Ourg bones", "Hardened dragon bones",
    "Dragonkin bones", "Spirit memento", "Dinosaur bones", "Frost dragon bones",
    "Reinforced dragon bones", "Robust memento", "Powerful memento",
    "White candle", "Regular ritual candle", "Greater ritual candle", "Greater flaming skull",
    "Thread", "Spider silk hood", "Spider silk robe top", "Spider silk robe bottom",
    "Spider silk gloves", "Spider silk boots", "Mystic hat", "Mystic robe top",
    "Mystic robe bottom", "Mystic gloves", "Mystic boots", "Springsheared wool",
    "Summerdown wool", "Fallfaced wool", "Winterwold wool", "Hood of subjugation",
    "Garb of subjugation", "Gown of subjugation", "Gloves of subjugation",
    "Boots of subjugation", "Algarum thread", "Bronze bar", "Iron bar", "Steel bar",
    "Adamant bar", "Rune bar", "Orikalkum bar", "Necronium bar", "Bane bar",
]

lock = threading.Lock()


def log(msg):
    print(datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False)
    os.replace(tmp, path)


def fetch_prices():
    prices = {}
    for i in range(0, len(ITEMS), 25):
        names = "|".join(ITEMS[i:i + 25])
        url = PRICE_URL + "?" + urllib.parse.urlencode({"name": names})
        req = urllib.request.Request(url, headers={"User-Agent": "ritual-calc/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
        for name, info in data.items():
            if isinstance(info, dict) and isinstance(info.get("price"), (int, float)):
                prices[name] = info["price"]
    prices["Ourg bones (General Graardor)"] = prices.get("Ourg bones", 0)
    return prices


def price_loop():
    while True:
        cached = read_json(PRICES, {})
        age = time.time() - cached.get("ts", 0)
        if age >= REFRESH:
            try:
                prices = fetch_prices()
                if prices:
                    with lock:
                        write_json(PRICES, {"ts": time.time(), "updated": datetime.now(TZ).strftime("%Y-%m-%d"), "prices": prices})
                    log(f"preços atualizados ({len(prices)} itens)")
                wait = REFRESH
            except Exception as exc:  # rede fora: tenta de novo em 30 min
                log(f"falha ao buscar preços: {exc}")
                wait = 1800
        else:
            wait = REFRESH - age
        time.sleep(max(60, wait))


class Handler(BaseHTTPRequestHandler):
    server_version = "rs3-rituais"

    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            with open(os.path.join(STATIC, "index.html"), "rb") as fh:
                self.send(200, fh.read(), "text/html; charset=utf-8")
        elif path == "/health":
            self.send(200, {"status": "ok"})
        elif path == "/api/state":
            with lock:
                self.send(200, read_json(STATE, {}))
        elif path == "/api/prices":
            with lock:
                cached = read_json(PRICES, {})
            self.send(200, {"updated": cached.get("updated"), "prices": cached.get("prices", {})})
        else:
            self.send(404, {"status": "not_found"})

    def do_PUT(self):
        if urllib.parse.urlparse(self.path).path != "/api/state":
            self.send(404, {"status": "not_found"})
            return
        size = int(self.headers.get("Content-Length") or 0)
        if size <= 0 or size > MAX_BODY:
            self.send(413, {"status": "tamanho_invalido"})
            return
        try:
            state = json.loads(self.rfile.read(size))
        except ValueError:
            self.send(400, {"status": "json_invalido"})
            return
        if not isinstance(state, dict) or not isinstance(state.get("rows"), list):
            self.send(400, {"status": "estado_invalido"})
            return
        with lock:
            write_json(STATE, state)
        self.send(200, {"status": "ok"})


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    threading.Thread(target=price_loop, daemon=True).start()
    port = int(os.environ.get("PORT", "8000"))
    log(f"ouvindo na porta {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
