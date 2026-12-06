"""Servidor dos utilitários de RS3: página inicial, módulos, preços do GE e consulta aos hiscores.

A configuração de cada módulo fica no navegador de quem usa (localStorage), não no servidor."""
import json
import os
import re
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
PRICE_URL = "https://chisel.weirdgloop.org/gazproj/gazbot/rs_dump.json"  # todos os itens do GE
HISCORE_URL = "https://secure.runescape.com/m=hiscore/index_lite.ws"
SKILLS = ["Overall", "Attack", "Defence", "Strength", "Constitution", "Ranged", "Prayer", "Magic", "Cooking",
          "Woodcutting", "Fletching", "Fishing", "Firemaking", "Crafting", "Smithing", "Mining", "Herblore",
          "Agility", "Thieving", "Slayer", "Farming", "Runecrafting", "Hunter", "Construction", "Summoning",
          "Dungeoneering", "Divination", "Invention", "Archaeology", "Necromancy"]
PLAYER = re.compile(r"^[A-Za-z0-9 _-]{1,12}$")
PRICE_COOLDOWN = int(os.environ.get("PRICE_COOLDOWN", "180"))  # segundos entre atualizações
PRICE_MAX = 16 * 1024 * 1024
HISCORE_LIMIT = int(os.environ.get("HISCORE_LIMIT", "10"))  # consultas por IP por minuto
HISCORE_CACHE = 60  # segundos
SEC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                               "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                               "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
                               "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
}
TZ = ZoneInfo("America/Sao_Paulo")
MOD_ID = re.compile(r"^[a-z0-9-]+$")
CTYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".ico": "image/x-icon",
}

lock = threading.Lock()
hs_lock = threading.Lock()
hs_hits = {}   # ip -> horários das últimas consultas
hs_cache = {}  # nick -> (horário, skills)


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
ALIASES = {k: v for m in MODULES.values() for k, v in m.get("apelidos_ge", {}).items()}


def fetch_prices():
    """Preço de todos os itens do GE (nome -> gp), mais os apelidos dos módulos."""
    req = urllib.request.Request(PRICE_URL, headers={"User-Agent": "rs3-utils/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read(PRICE_MAX + 1)[:PRICE_MAX])
    prices = {}
    for info in data.values():
        if isinstance(info, dict) and isinstance(info.get("name"), str) and isinstance(info.get("price"), (int, float)):
            prices[info["name"]] = info["price"]
    for alias, name in ALIASES.items():
        prices[alias] = prices.get(name, 0)
    return prices


refresh_lock = threading.Lock()


def refresh_prices():
    """Atualiza na hora, respeitando o intervalo mínimo. Devolve (código HTTP, corpo)."""
    if not refresh_lock.acquire(blocking=False):
        return 429, {"status": "atualizando", "retry_in": 5}
    try:
        wait = int(PRICE_COOLDOWN - (time.time() - read_json(PRICES, {}).get("ts", 0)))
        if wait > 0:
            return 429, {"status": "aguarde", "retry_in": wait}
        try:
            prices = fetch_prices()
        except Exception as exc:
            log(f"falha ao buscar preços: {exc}")
            return 502, {"status": "erro"}
        if not prices:
            return 502, {"status": "erro"}
        with lock:
            write_json(PRICES, {"ts": time.time(), "updated": datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), "prices": prices})
        log(f"preços atualizados ({len(prices)} itens)")
        return 200, prices_body()
    finally:
        refresh_lock.release()


def prices_body():
    with lock:
        cached = read_json(PRICES, {})
    wait = max(0, int(PRICE_COOLDOWN - (time.time() - cached.get("ts", 0))))
    return {"updated": cached.get("updated"), "retry_in": wait, "prices": cached.get("prices", {})}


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


def hiscore_allowed(ip):
    now = time.time()
    with hs_lock:
        hits = [t for t in hs_hits.get(ip, []) if now - t < 60]
        if len(hits) >= HISCORE_LIMIT:
            hs_hits[ip] = hits
            return False
        hits.append(now)
        hs_hits[ip] = hits
        if len(hs_hits) > 5000:  # não deixa a tabela crescer sem fim
            for k in [k for k, v in hs_hits.items() if not v or now - v[-1] >= 60]:
                del hs_hits[k]
        return True


def hiscore_cached(player):
    key = player.lower()
    now = time.time()
    with hs_lock:
        hit = hs_cache.get(key)
        if hit and now - hit[0] < HISCORE_CACHE:
            return hit[1]
    skills = fetch_hiscore(player)
    with hs_lock:
        if len(hs_cache) > 1000:
            hs_cache.clear()
        hs_cache[key] = (now, skills)
    return skills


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
        for k, v in {**SEC_HEADERS, **(extra or {})}.items():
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
        elif mod and rest == "api/prices" or path == "/api/prices":
            self.send(200, prices_body())
        elif mod:
            self.send_file(os.path.join(MODULES_DIR, mod), rest if rest != "module.json" else "-")
        elif path == "/health":
            self.send(200, {"status": "ok"})
        elif path == "/api/hiscore":
            player = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("player", [""])[0].strip()
            if not PLAYER.match(player):
                self.send(400, {"status": "nick_invalido"})
                return
            ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
            if not hiscore_allowed(ip):
                self.send(429, {"status": "muitas_consultas"}, extra={"Retry-After": "60"})
                return
            try:
                skills = hiscore_cached(player)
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


    def do_POST(self):
        mod, rest, path = self.route()
        if path == "/api/prices/refresh" or (mod and rest == "api/prices/refresh"):
            code, body = refresh_prices()
            self.send(code, body)
        else:
            self.send(404, {"status": "not_found"})


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(PRICES):  # primeira vez: sem cache nenhum, busca uma vez
        refresh_prices()
    port = int(os.environ.get("PORT", "8000"))
    log(f"ouvindo na porta {port} ({', '.join(MODULES) or 'sem módulos'})")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
