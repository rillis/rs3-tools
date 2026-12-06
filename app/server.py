"""Servidor dos utilitários de RS3: página inicial, módulos, estado de cada módulo e preços do GE."""
import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
MODULES_DIR = os.path.join(BASE, "modules")
DATA = os.environ.get("DATA_DIR", "/data")
PRICES = os.path.join(DATA, "prices.json")
PRICE_URL = "https://api.weirdgloop.org/exchange/history/rs/latest"
HISCORE_URL = "https://secure.runescape.com/m=hiscore/index_lite.ws"
SKILLS = ["Overall", "Attack", "Defence", "Strength", "Constitution", "Ranged", "Prayer", "Magic", "Cooking",
          "Woodcutting", "Fletching", "Fishing", "Firemaking", "Crafting", "Smithing", "Mining", "Herblore",
          "Agility", "Thieving", "Slayer", "Farming", "Runecrafting", "Hunter", "Construction", "Summoning",
          "Dungeoneering", "Divination", "Invention", "Archaeology", "Necromancy"]
PLAYER = re.compile(r"^[A-Za-z0-9 _-]{1,12}$")
REFRESH = int(os.environ.get("PRICE_REFRESH_HOURS", "6")) * 3600
MAX_BODY = 2 * 1024 * 1024
TZ = ZoneInfo("America/Sao_Paulo")
MOD_ID = re.compile(r"^[a-z0-9-]+$")
CTYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".ico": "image/x-icon",
}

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
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False)
    os.replace(tmp, path)


def load_modules():
    """Cada pasta em modules/ com um module.json é um módulo, servido em /<pasta>/."""
    mods = {}
    for name in sorted(os.listdir(MODULES_DIR)):
        meta = read_json(os.path.join(MODULES_DIR, name, "module.json"), None)
        if MOD_ID.match(name) and isinstance(meta, dict):
            mods[name] = meta
    return mods


MODULES = load_modules()
ITEMS = sorted({i for m in MODULES.values() for i in m.get("itens_ge", [])})
ALIASES = {k: v for m in MODULES.values() for k, v in m.get("apelidos_ge", {}).items()}


def state_path(mod):
    return os.path.join(DATA, mod, "state.json")


def migrate_old_state():
    """Versão anterior guardava o estado dos rituais em data/state.json."""
    old = os.path.join(DATA, "state.json")
    if os.path.exists(old) and "rituais" in MODULES and not os.path.exists(state_path("rituais")):
        os.makedirs(os.path.dirname(state_path("rituais")), exist_ok=True)
        shutil.move(old, state_path("rituais"))
        log("estado antigo movido para data/rituais/state.json")


def fetch_prices():
    prices = {}
    for i in range(0, len(ITEMS), 25):
        names = "|".join(ITEMS[i:i + 25])
        url = PRICE_URL + "?" + urllib.parse.urlencode({"name": names})
        req = urllib.request.Request(url, headers={"User-Agent": "rs3-utils/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
        for name, info in data.items():
            if isinstance(info, dict) and isinstance(info.get("price"), (int, float)):
                prices[name] = info["price"]
    for alias, name in ALIASES.items():
        prices[alias] = prices.get(name, 0)
    return prices


def fetch_hiscore(player):
    """Skills do jogador nos hiscores oficiais (rank, level, xp; -1 quando fora do ranking)."""
    url = HISCORE_URL + "?" + urllib.parse.urlencode({"player": player})
    req = urllib.request.Request(url, headers={"User-Agent": "rs3-utils/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            lines = resp.read().decode().splitlines()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    skills = {}
    for name, line in zip(SKILLS, lines):
        parts = line.split(",")
        if len(parts) == 3:
            rank, level, xp = (int(x) for x in parts)
            skills[name] = {"rank": rank, "level": level, "xp": xp}
    return skills


def price_loop():
    while True:
        cached = read_json(PRICES, {})
        age = time.time() - cached.get("ts", 0)
        missing = set(ITEMS) - set(cached.get("items", []))
        if ITEMS and (age >= REFRESH or missing):
            try:
                prices = fetch_prices()
                if prices:
                    with lock:
                        write_json(PRICES, {"ts": time.time(), "updated": datetime.now(TZ).strftime("%Y-%m-%d"),
                                            "items": ITEMS, "prices": prices})
                    log(f"preços atualizados ({len(prices)} itens)")
                wait = REFRESH
            except Exception as exc:  # rede fora: tenta de novo em 30 min
                log(f"falha ao buscar preços: {exc}")
                wait = 1800
        else:
            wait = REFRESH - age
        time.sleep(max(60, wait))


class Handler(BaseHTTPRequestHandler):
    server_version = "rs3-utils"

    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, root, rel):
        path = os.path.realpath(os.path.join(root, rel or "index.html"))
        if not path.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(path):
            self.send(404, {"status": "not_found"})
            return
        with open(path, "rb") as fh:
            self.send(200, fh.read(), CTYPES.get(os.path.splitext(path)[1], "application/octet-stream"))

    def route(self):
        """Devolve (módulo, resto do caminho) para /<módulo>/..., ou (None, caminho)."""
        path = urllib.parse.urlparse(self.path).path
        parts = path.lstrip("/").split("/", 1)
        if parts[0] in MODULES:
            return parts[0], parts[1] if len(parts) > 1 else None, path
        return None, path.lstrip("/"), path

    def do_GET(self):
        mod, rest, path = self.route()
        if mod and rest is None:
            self.send(301, b"", "text/plain", {"Location": f"/{mod}/"})
        elif mod and rest == "api/state":
            with lock:
                self.send(200, read_json(state_path(mod), {}))
        elif mod and rest == "api/prices" or path == "/api/prices":
            with lock:
                cached = read_json(PRICES, {})
            self.send(200, {"updated": cached.get("updated"), "prices": cached.get("prices", {})})
        elif mod:
            self.send_file(os.path.join(MODULES_DIR, mod), rest if rest != "module.json" else "-")
        elif path == "/health":
            self.send(200, {"status": "ok"})
        elif path == "/api/hiscore":
            player = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("player", [""])[0].strip()
            if not PLAYER.match(player):
                self.send(400, {"status": "nick_invalido"})
                return
            try:
                skills = fetch_hiscore(player)
            except Exception as exc:
                log(f"falha nos hiscores: {exc}")
                self.send(502, {"status": "erro"})
                return
            if skills is None:
                self.send(404, {"status": "nao_encontrado"})
            else:
                self.send(200, {"status": "ok", "player": player, "skills": skills})
        elif path == "/api/modules":
            self.send(200, [{"id": k, "nome": m.get("nome", k), "descricao": m.get("descricao", ""),
                             "ordem": m.get("ordem", 99)} for k, m in MODULES.items()])
        else:
            self.send_file(STATIC, rest)

    def do_PUT(self):
        mod, rest, _ = self.route()
        if not mod or rest != "api/state":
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
        if not isinstance(state, dict):
            self.send(400, {"status": "estado_invalido"})
            return
        with lock:
            write_json(state_path(mod), state)
        self.send(200, {"status": "ok"})


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    migrate_old_state()
    threading.Thread(target=price_loop, daemon=True).start()
    port = int(os.environ.get("PORT", "8000"))
    log(f"ouvindo na porta {port} ({', '.join(MODULES) or 'sem módulos'})")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
