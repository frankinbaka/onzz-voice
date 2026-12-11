"""Pedidos genéricos: "abrir X", "pesquisar Y (no site Z)", "fechar X" — sem precisar cadastrar comando."""
import glob
import os
import re
import time
import urllib.parse

from . import brands, pcinfo, places

OPEN = {"abrir", "abre", "abra", "abri", "abro", "abriu", "abrindo", "inicia", "iniciar", "inicie", "executa", "executar", "execute",
        "entra", "entrar", "entre", "acessa", "acessar", "acesse", "roda", "rodar", "liga", "ligar", "bota", "coloca", "mostra", "mostrar", "mostre"}
SEARCH = {"pesquisa", "pesquisar", "pesquise", "procura", "procurar", "procure", "busca", "buscar", "busque",
          "pesquisando", "procurando"}
CLOSE = {"fecha", "fechar", "feche", "encerra", "encerrar", "encerre", "finaliza", "finalizar", "mata", "matar"}
SITE_PREP = {"no", "na", "em", "pelo", "pela", "do", "da"}

SEARCH_URLS = {
    "YouTube": "https://www.youtube.com/results?search_query={q}",
    "Google": "https://www.google.com/search?q={q}",
    "Netflix": "https://www.netflix.com/search?q={q}",
    "Amazon": "https://www.amazon.com.br/s?k={q}",
    "Mercado Livre": "https://lista.mercadolivre.com.br/{q}",
    "Shopee": "https://shopee.com.br/search?keyword={q}",
    "AliExpress": "https://pt.aliexpress.com/w/wholesale-{q}.html",
    "Spotify": "https://open.spotify.com/search/{q}",
    "YouTube Music": "https://music.youtube.com/search?q={q}",
    "TikTok": "https://www.tiktok.com/search?q={q}",
    "Twitter": "https://x.com/search?q={q}",
    "Twitch": "https://www.twitch.tv/search?term={q}",
    "Pinterest": "https://www.pinterest.com/search/pins/?q={q}",
    "Reddit": "https://www.reddit.com/search/?q={q}",
    "Wikipedia": "https://pt.wikipedia.org/w/index.php?search={q}",
    "Google Maps": "https://www.google.com/maps/search/{q}",
    "Prime Video": "https://www.primevideo.com/search/ref=atv_nb_sr?phrase={q}",
    "Steam": "https://store.steampowered.com/search/?term={q}",
    "Epic Games": "https://store.epicgames.com/pt-BR/browse?q={q}",
    "GitHub": "https://github.com/search?q={q}",
    "Crunchyroll": "https://www.crunchyroll.com/pt-br/search?q={q}",
    "Globoplay": "https://globoplay.globo.com/busca/?q={q}",
    "LinkedIn": "https://www.linkedin.com/search/results/all/?keywords={q}",
    "Instagram": "https://www.instagram.com/explore/search/keyword/?q={q}",
    "Facebook": "https://www.facebook.com/search/top?q={q}",
    "ChatGPT": "https://chatgpt.com/?q={q}",
    "Shein": "https://br.shein.com/pdsearch/{q}",
    "iFood": "https://www.ifood.com.br/busca?q={q}",
}

IGNORE_SHORTCUTS = ("uninstall", "desinstalar", "readme", "read me", "help", "ajuda", "documentation",
                    "documentacao", "website", "manual", "release notes", "faq", "what's new", "whats new",
                    "reference", "license", "eula", "samples", "support")


class Context:
    last_site = None
    last_time = 0.0

    @classmethod
    def remember(cls, name):
        cls.last_site, cls.last_time = name, time.time()

    @classmethod
    def recent(cls, seconds=300):
        return cls.last_site if time.time() - cls.last_time < seconds else None


def note_url(url):
    """Lembra o site aberto por um comando cadastrado (para "pesquisa X" logo depois)."""
    host = urllib.parse.urlparse(url if "://" in url else "https://" + url).netloc.lower()
    for name, u, _ in brands.BRANDS:
        if u and urllib.parse.urlparse(u).netloc.lower() == host:
            Context.remember(name)
            return


_PROGRAMS = {"time": 0, "items": []}


def _start_apps():
    """Tudo o que aparece no menu Iniciar, inclusive apps da Microsoft Store (Calculadora, Notas...)."""
    import json
    import subprocess
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
                       capture_output=True, text=True, timeout=20, creationflags=0x08000000,
                       encoding="utf-8", errors="replace")
    data = json.loads(r.stdout or "[]")
    out = []
    for d in data if isinstance(data, list) else [data]:
        app_id = d["AppID"]
        # caminhos (C:\...) e links (steam://...) abrem direto; apps da Store pelo AppsFolder
        direct = "://" in app_id or (len(app_id) > 2 and app_id[1] == ":")
        out.append((d["Name"], app_id if direct else "shell:AppsFolder\\" + app_id))
    return out


def programs():
    """Programas do menu Iniciar e atalhos da área de trabalho: [(nome, como abrir)]."""
    if time.time() - _PROGRAMS["time"] < 600:
        return _PROGRAMS["items"]
    items, seen = [], set()
    try:
        for name, target in _start_apps():
            low = name.lower()
            if not any(w in low for w in IGNORE_SHORTCUTS) and low not in seen:
                seen.add(low)
                items.append((name, target))
    except Exception:
        pass
    dirs = [os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
            os.path.expandvars(r"%AppData%\Microsoft\Windows\Start Menu\Programs"),
            os.path.expandvars(r"%Public%\Desktop"), os.path.join(os.path.expanduser("~"), "Desktop")]
    for d in dirs:
        for path in glob.glob(os.path.join(d, "**", "*.lnk"), recursive=True) + glob.glob(os.path.join(d, "*.url")):
            name = os.path.splitext(os.path.basename(path))[0]
            low = name.lower()
            if any(w in low for w in IGNORE_SHORTCUTS) or low in seen:
                continue
            seen.add(low)
            items.append((name, path))
    _PROGRAMS.update(time=time.time(), items=items)
    return items


GENERIC = {"launcher", "app", "desktop", "client", "for", "windows", "64", "x64", "bit", "64bit"}


def _variants(name):
    toks = brands.normalize(re.sub(r"\(.*?\)", "", name))
    yield toks, 1.0
    core = [t for t in toks if t not in GENERIC]
    if core and core != toks:  # "Epic Games Launcher" também vale como "epic games"
        yield core, 1.0
    for i in range(len(toks)):  # partes do nome ("chrome" em "google chrome"), valendo um pouco menos
        for j in range(i + 1, len(toks) + 1):
            if (i, j) != (0, len(toks)) and len("".join(toks[i:j])) >= 3:
                yield toks[i:j], 0.95


def find_program(target):
    tk = brands.key(target)
    best, score = None, 0.0
    for name, path in programs():
        for toks, weight in _variants(name):
            s = brands.similarity(tk, brands.key(toks)) * weight
            if s > score:
                best, score = (name, path), s
    return best, score


def _raw_words(text):
    return re.findall(r"[0-9a-zà-ÿ]+", text.lower())


def _strip(tokens):
    while tokens and tokens[0] in brands.FILLERS | {"sobre", "por", "pelo", "pela", "isso", "que"}:
        tokens = tokens[1:]
    return tokens


def _open_url(url, cfg):
    from .actions import open_url
    open_url(url, cfg.get("browser", "chrome"))


def verb_of(text):
    for i, t in enumerate(brands.normalize(text)):
        if t in SEARCH:
            return "search", i
        if t in CLOSE:
            return "close", i
        if t in OPEN:
            return "open", i
    return None, -1


def handle(text, cfg):
    """Tenta resolver o pedido sozinho. Devolve a frase para falar, ou None se não for com ele."""
    kind, i = verb_of(text)
    if not kind:
        return None
    norm = brands.normalize(text)
    raw = _raw_words(text)
    if len(raw) != len(norm):
        raw = norm
    rest_n, rest_r = norm[i + 1:], raw[i + 1:]

    if kind == "search":
        site, query = None, rest_r
        for k in range(len(rest_n) - 1, -1, -1):  # "... no youtube" no fim da frase
            if rest_n[k] in SITE_PREP and k + 1 < len(rest_n):
                name, _ = brands.find(rest_n[k + 1:])
                if name in SEARCH_URLS:
                    site, query = name, rest_r[:k]
                    break
        query = _strip(query)
        if not query:
            return "O que você quer que eu pesquise?"
        site = site or (Context.recent() if Context.recent() in SEARCH_URLS else None) or "Google"
        q = " ".join(query)
        _open_url(SEARCH_URLS[site].format(q=urllib.parse.quote_plus(q)), cfg)
        Context.remember(site)
        return f"Pesquisando {q} no {site}"

    target = _strip(rest_n)
    if not target:
        return None
    if kind == "close":
        # "fecha a janela/pasta X" procura primeiro pelo título da janela; senão, primeiro pelo programa
        clean = [t for t in target if t not in pcinfo.WINDOW_WORDS] or target
        tries = ((lambda: pcinfo.close_window(clean), lambda: pcinfo.close_app(clean))
                 if set(target) & pcinfo.WINDOW_WORDS else
                 (lambda: pcinfo.close_app(clean), lambda: pcinfo.close_window(clean)))
        for t in tries:
            r = t()
            if r:
                return r
        return f"Não encontrei nada aberto chamado {' '.join(clean)}"

    # abrir: pasta/tela do Windows, programa instalado ou site conhecido
    place = places.match(target)
    if place:
        places.open_place(place[1])
        return f"Abrindo {place[0]}"
    brand, bscore = brands.find(target)
    prog, pscore = find_program(target)
    url = brands.url_of(brand) if brand else None
    if prog and pscore >= 0.84 and (pscore >= bscore or not url):
        os.startfile(prog[1])
        if brand:
            Context.remember(brand)
        return f"Abrindo {prog[0]}"
    if url:
        _open_url(url, cfg)
        Context.remember(brand)
        return f"Abrindo {brand}"
    if brand:
        return f"Não encontrei o {brand} instalado neste PC"
    return None
