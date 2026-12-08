"""Servidor dos utilitários de RS3: página inicial, módulos, preços do GE e consulta aos hiscores.

A configuração de cada módulo fica no navegador de quem usa (localStorage), não no servidor."""
import hashlib
import json
import os
import re
import unicodedata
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
ICON_URL = "https://secure.runescape.com/m=itemdb_rs/obj_sprite.gif?id={}"  # ícone oficial do item
WIKI_ICON_URL = "https://runescape.wiki/images/{}.png"  # usado quando o ícone oficial vem vazio
BLANK_ICON = "708bfb01b0004209af2567716865622e"  # md5 do sprite 32x32 todo transparente que a Jagex manda para alguns itens
ICONS = os.path.join(DATA, "icons")
ICON_MAX = 256 * 1024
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
    prices, items = {}, []
    for info in data.values():
        if isinstance(info, dict) and isinstance(info.get("name"), str) and isinstance(info.get("price"), (int, float)):
            prices[info["name"]] = info["price"]
            if isinstance(info.get("id"), int):
                pt = info.get("name_pt") if isinstance(info.get("name_pt"), str) else ""
                items.append([info["id"], info["name"], pt])
    for alias, name in ALIASES.items():
        prices[alias] = prices.get(name, 0)
    return prices, items


refresh_lock = threading.Lock()


def refresh_prices(force=False):
    """Atualiza na hora, respeitando o intervalo mínimo. Devolve (código HTTP, corpo)."""
    if not refresh_lock.acquire(blocking=False):
        return 429, {"status": "atualizando", "retry_in": 5}
    try:
        wait = int(PRICE_COOLDOWN - (time.time() - read_json(PRICES, {}).get("ts", 0)))
        if wait > 0 and not force:
            return 429, {"status": "aguarde", "retry_in": wait}
        try:
            prices, items = fetch_prices()
        except Exception as exc:
            log(f"falha ao buscar preços: {exc}")
            return 502, {"status": "erro"}
        if not prices:
            return 502, {"status": "erro"}
        with lock:
            write_json(PRICES, {"ts": time.time(), "updated": datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), "prices": prices, "items": items})
        log(f"preços atualizados ({len(prices)} itens)")
        return 200, prices_body()
    finally:
        refresh_lock.release()


def norm(text):
    """Minúsculas e sem acento, para a busca achar "runa da morte" e "Runa da Morte"."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


item_cache = {"ts": None, "items": [], "by_id": {}}


def item_index():
    """Itens do GE (id, nome, nome em português, preço), relidos quando o cache de preços muda."""
    with lock:
        try:
            mtime = os.path.getmtime(PRICES)
        except OSError:
            return item_cache
        if item_cache["ts"] != mtime:
            cached = read_json(PRICES, {})
            prices = cached.get("prices", {})
            items = [{"id": i, "nome": n, "pt": pt, "preco": prices.get(n, 0), "_k": norm(n), "_kp": norm(pt)}
                     for i, n, pt in cached.get("items", [])]
            item_cache.update(ts=mtime, items=items, by_id={it["id"]: it for it in items})
        return item_cache


def public(it):
    return {k: v for k, v in it.items() if not k.startswith("_")}


def search_items(q, limit=20):
    q = norm(q.strip())
    if len(q) < 2:
        return []
    hits = []
    for it in item_index()["items"]:
        for key in (it["_k"], it["_kp"]):
            pos = key.find(q)
            if pos >= 0:
                # primeiro quem começa com o texto, depois começo de palavra, depois o resto; nomes curtos antes
                rank = 0 if pos == 0 else 1 if key[pos - 1] == " " else 2
                hits.append((rank, len(it["_k"]), it["nome"], it))
                break
    hits.sort(key=lambda h: h[:3])
    return [public(h[3]) for h in hits[:limit]]


wiki_miss = {}  # item -> horário da última tentativa sem sucesso na wiki


def fetch_image(url, ctype):
    req = urllib.request.Request(url, headers={"User-Agent": "rs3-utils/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read(ICON_MAX + 1)
        if resp.headers.get_content_type() != ctype or len(body) > ICON_MAX:
            raise ValueError("resposta inesperada")
    return body


def store(path, body):
    os.makedirs(ICONS, exist_ok=True)
    tmp = f"{path}.{threading.get_ident()}.tmp"
    with open(tmp, "wb") as fh:
        fh.write(body)
    os.replace(tmp, path)


def item_icon(item_id):
    """Ícone do item e o tipo dele, baixado uma vez e guardado no disco.

    Vem o GIF oficial do GE; quando a Jagex manda o sprite vazio, usa o PNG da RuneScape Wiki."""
    png = os.path.join(ICONS, f"{item_id}.png")
    if os.path.isfile(png):
        with open(png, "rb") as fh:
            return fh.read(), "image/png"
    gif = os.path.join(ICONS, f"{item_id}.gif")
    if os.path.isfile(gif):
        with open(gif, "rb") as fh:
            body = fh.read()
    else:
        body = fetch_image(ICON_URL.format(item_id), "image/gif")
        store(gif, body)
    if hashlib.md5(body).hexdigest() != BLANK_ICON or time.time() - wiki_miss.get(item_id, 0) < 3600:
        return body, "image/gif"
    name = item_index()["by_id"][item_id]["nome"].replace(" ", "_")
    try:
        wiki = fetch_image(WIKI_ICON_URL.format(urllib.parse.quote(name)), "image/png")
    except Exception as exc:
        wiki_miss[item_id] = time.time()
        log(f"ícone {item_id} vazio e sem imagem na wiki: {exc}")
        return body, "image/gif"
    store(png, wiki)
    return wiki, "image/png"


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
        for k, v in {"Cache-Control": "no-store", **SEC_HEADERS, **(extra or {})}.items():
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
        elif path == "/api/items":
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "ids" in qs:  # preço atual dos itens já escolhidos
                by_id = item_index()["by_id"]
                ids = [int(x) for x in qs["ids"][0].split(",")[:500] if x.isdigit()]
                self.send(200, {"itens": [public(by_id[i]) for i in ids if i in by_id], "updated": prices_body()["updated"]})
            else:
                self.send(200, {"itens": search_items(qs.get("q", [""])[0][:60])})
        elif path.startswith("/api/icon/"):
            m = re.fullmatch(r"/api/icon/(\d{1,7})\.gif", path)
            item_id = int(m.group(1)) if m else None
            if item_id is None or item_id not in item_index()["by_id"]:
                self.send(404, {"status": "not_found"})
                return
            try:
                body, ctype = item_icon(item_id)
            except Exception as exc:
                log(f"falha no ícone {item_id}: {exc}")
                self.send(502, {"status": "erro"})
                return
            self.send(200, body, ctype, {"Cache-Control": "public, max-age=604800"})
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
    if "items" not in read_json(PRICES, {}):  # primeira vez (ou cache sem a lista de itens): busca uma vez
        refresh_prices(force=True)
    port = int(os.environ.get("PORT", "8000"))
    log(f"ouvindo na porta {port} ({', '.join(MODULES) or 'sem módulos'})")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
