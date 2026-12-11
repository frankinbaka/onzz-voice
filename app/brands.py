"""Nomes de apps, sites, redes sociais e jogos (muitos em inglês) e como reconhecê-los pelo som.

O modelo de voz em português não conhece "Netflix", "Discord" etc. e escreve algo parecido
("néti fliques"). Aqui cada nome tem um site (quando existe) e as formas aportuguesadas que o
reconhecimento costuma produzir; brand_aliases.json traz as formas medidas com áudio de teste
(tools/learn_brands.py).
"""
import difflib
import json
import os
import re
import unicodedata

# (nome, site ou None, formas faladas extras escritas como se pronuncia em português)
BRANDS = [
    ("Netflix", "https://www.netflix.com", ["netiflix", "nétflix", "neti flix"]),
    ("YouTube", "https://www.youtube.com", ["iutubi", "iu tubi", "iutube"]),
    ("YouTube Music", "https://music.youtube.com", ["iutubi music", "iutubi miusic"]),
    ("Facebook", "https://www.facebook.com", ["feicebuque", "face"]),
    ("Instagram", "https://www.instagram.com", ["insta", "instagrama"]),
    ("WhatsApp", "https://web.whatsapp.com", ["uatsapi", "zap", "zapzap", "uats"]),
    ("TikTok", "https://www.tiktok.com", ["tiquitoque", "tique toque"]),
    ("Twitter", "https://x.com", ["tuiter", "tuíter"]),
    ("Threads", "https://www.threads.net", ["thredes", "trédis"]),
    ("Kwai", "https://www.kwai.com", ["cuai", "cuái"]),
    ("Spotify", "https://open.spotify.com", ["espotifai", "spotifai"]),
    ("Deezer", "https://www.deezer.com", ["dízer", "deezer"]),
    ("SoundCloud", "https://soundcloud.com", ["saundi cloud", "saund claud"]),
    ("Discord", "https://discord.com/app", ["discorde", "discordi"]),
    ("Twitch", "https://www.twitch.tv", ["tuitch", "tuiti"]),
    ("Kick", "https://kick.com", ["quique", "kique"]),
    ("Steam", "https://store.steampowered.com", ["estim", "istim", "stim"]),
    ("Epic Games", "https://store.epicgames.com", ["épic games", "epique gueimes", "epic"]),
    ("Riot Client", None, ["raiot", "raiote"]),
    ("Xbox", "https://www.xbox.com", ["xis box", "équis box", "xisbox"]),
    ("PlayStation", "https://www.playstation.com", ["pleistation", "pleisteixon"]),
    ("GeForce Now", "https://play.geforcenow.com", ["djiforce", "geforce"]),
    ("Google", "https://www.google.com", ["gugou", "gugol", "gugle"]),
    ("Gmail", "https://mail.google.com", ["djimeil", "gemeil", "jimeil"]),
    ("Google Drive", "https://drive.google.com", ["gugou draive", "draive"]),
    ("Google Maps", "https://maps.google.com", ["gugou meps", "meps"]),
    ("Google Tradutor", "https://translate.google.com", ["tradutor"]),
    ("Google Fotos", "https://photos.google.com", ["gugou fotos"]),
    ("Chrome", None, ["crome", "cromi", "crôme"]),
    ("Opera", None, ["ópera", "opera gx"]),
    ("Firefox", None, ["faier fox", "faierfox"]),
    ("Edge", None, ["edji", "édji"]),
    ("Amazon", "https://www.amazon.com.br", ["amazom", "amazôn"]),
    ("Prime Video", "https://www.primevideo.com", ["praime video", "praime vídeo"]),
    ("Disney Plus", "https://www.disneyplus.com", ["disnei plus", "disnei"]),
    ("Max", "https://www.max.com", ["méx", "eichbiou max", "hbo max"]),
    ("Globoplay", "https://globoplay.globo.com", ["globo play", "globoplei"]),
    ("Crunchyroll", "https://www.crunchyroll.com", ["cranchirol", "crunchi rol"]),
    ("Pinterest", "https://www.pinterest.com", ["pinterésti", "pinteres"]),
    ("LinkedIn", "https://www.linkedin.com", ["linquedin", "linkedin"]),
    ("Reddit", "https://www.reddit.com", ["rédit", "redi"]),
    ("Telegram", "https://web.telegram.org", ["telegrama", "télegram"]),
    ("Snapchat", "https://www.snapchat.com", ["esnap", "snapechat"]),
    ("Tinder", "https://tinder.com", ["tínder"]),
    ("ChatGPT", "https://chatgpt.com", ["chat gpt", "chat gê pê tê", "tchat gpt"]),
    ("Claude", "https://claude.ai", ["clóde", "claude"]),
    ("Gemini", "https://gemini.google.com", ["gêmini", "djemini"]),
    ("Copilot", "https://copilot.microsoft.com", ["copailot", "copaileto"]),
    ("Canva", "https://www.canva.com", ["cânva", "canvas"]),
    ("CapCut", None, ["quepi cat", "kepcat", "cap cut", "quepcat"]),
    ("Photoshop", None, ["fotoxópi", "fotoshop"]),
    ("Premiere", None, ["premier", "premiér"]),
    ("After Effects", None, ["after efects", "áfter efécts"]),
    ("OBS", None, ["ó bê esse", "obs studio"]),
    ("Visual Studio Code", None, ["vs code", "vê esse code", "visual studio"]),
    ("Notepad", None, ["noti pad", "notepad mais mais"]),
    ("Excel", "https://www.office.com/launch/excel", ["exél", "excel"]),
    ("Word", "https://www.office.com/launch/word", ["uord", "uórd"]),
    ("PowerPoint", "https://www.office.com/launch/powerpoint", ["pauer point", "pauerpoint"]),
    ("Outlook", "https://outlook.live.com", ["autluque", "autlook"]),
    ("Teams", "https://teams.microsoft.com", ["tims", "tíms"]),
    ("Zoom", "https://zoom.us", ["zum", "zúm"]),
    ("Skype", None, ["escaipe", "scaipe"]),
    ("Slack", "https://app.slack.com", ["eslaque", "slaque"]),
    ("Notion", "https://www.notion.so", ["nôuchion", "nochion"]),
    ("Trello", "https://trello.com", ["trélo"]),
    ("Figma", "https://www.figma.com", ["fíguima"]),
    ("Dropbox", "https://www.dropbox.com", ["dropi box"]),
    ("OneDrive", "https://onedrive.live.com", ["uan draive", "one drive"]),
    ("GitHub", "https://github.com", ["guit rabe", "github", "gitirrab"]),
    ("Wikipedia", "https://pt.wikipedia.org", ["uiquipédia", "wikipédia"]),
    ("Duolingo", "https://www.duolingo.com", ["duolingo"]),
    ("Mercado Livre", "https://www.mercadolivre.com.br", ["mercado livre"]),
    ("Mercado Pago", "https://www.mercadopago.com.br", ["mercado pago"]),
    ("Shopee", "https://shopee.com.br", ["xópi", "shopi", "chopi"]),
    ("AliExpress", "https://pt.aliexpress.com", ["ali express", "aliexpres"]),
    ("Shein", "https://br.shein.com", ["xein", "xi in", "shein"]),
    ("iFood", "https://www.ifood.com.br", ["aifud", "ai fud", "ifude"]),
    ("Uber", "https://m.uber.com", ["uber", "úber"]),
    ("Nubank", "https://nubank.com.br", ["nubanque", "nu bank"]),
    ("PicPay", "https://www.picpay.com", ["piquipei", "pic pay"]),
    ("Booking", "https://www.booking.com", ["buquin", "búking"]),
    ("Airbnb", "https://www.airbnb.com.br", ["érbi en bi", "airbnb"]),
    ("Waze", "https://www.waze.com/live-map", ["ueize", "uêiz"]),
    ("Roblox", "https://www.roblox.com", ["roblox", "robloque"]),
    ("Minecraft", None, ["maincraft", "mainecraft"]),
    ("Valorant", None, ["valorante", "valorant"]),
    ("League of Legends", None, ["lol", "liga das lendas", "lig of legends"]),
    ("Fortnite", None, ["fortinaite", "fortnait"]),
    ("GTA", None, ["gê tê a", "gta cinco", "gta"]),
    ("Counter Strike", None, ["cs", "cê esse", "counter", "caunter straique"]),
    ("Afterburner", None, ["after burner", "áfter bárner", "afterbarner"]),
    ("Wallpaper Engine", None, ["uolpeiper", "wallpaper"]),
    ("Logitech G HUB", None, ["lojitec", "g hub", "gê rub"]),
    ("NVIDIA", None, ["envídia", "nvidia"]),
    ("VLC", None, ["vê éle cê", "vlc"]),
    ("WinRAR", None, ["uinrar", "win rar"]),
    ("Audacity", None, ["odácity", "audaciti"]),
    ("Overwolf", None, ["ouver wolf", "overwolf"]),
    ("CurseForge", None, ["curse forge", "carse forge"]),
    ("Paint", None, ["peinti", "peint"]),
    ("Parsec", None, ["parséc"]),
    ("Hydra", None, ["ráidra", "hidra"]),
]

FILLERS = {"o", "a", "os", "as", "no", "na", "nos", "nas", "do", "da", "de", "um", "uma", "meu", "minha",
           "site", "app", "aplicativo", "programa", "jogo", "pra", "para", "me", "ai", "por", "favor"}


# verbos de pedido nunca fazem parte de um nome ("abre o counter strike")
VERBS = {"abrir", "abre", "abra", "abri", "abro", "abriu", "abrindo", "pesquisa", "pesquisar", "pesquise", "procura", "procurar", "busca",
         "buscar", "fecha", "fechar", "feche", "anota", "anote", "inicia", "iniciar", "entra", "entrar", "mostra", "mostrar"}


def normalize(text):
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", text).split()


RULES = [("sh", "x"), ("ch", "x"), ("ph", "f"), ("th", "t"), ("ck", "c"), ("qu", "c"), ("gu", "g"),
         ("k", "c"), ("w", "u"), ("y", "i"), ("ee", "i"), ("oo", "u"), ("ss", "s"), ("zz", "s"),
         ("ce", "se"), ("ci", "si"), ("z", "s"), ("x", "s"), ("h", "")]


def key(tokens):
    """Chave de som: 'netflix' e 'néti fliques' viram chaves parecidas."""
    s = "".join(tokens)
    for a, b in RULES:
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def skeleton(k):
    """Só as consoantes (e a primeira letra): ignora as vogais que o português acrescenta."""
    return (k[:1] + re.sub(r"[aeiou]", "", k[1:])) if k else k


def similarity(a, b):
    if a == b:
        return 1.0
    sa, sb = skeleton(a), skeleton(b)
    if min(len(sa), len(sb)) <= 2:  # nomes muito curtos: só som idêntico
        return 0.0
    if min(len(a), len(b)) / max(len(a), len(b)) < 0.6:  # tamanhos muito diferentes não são o mesmo nome
        return 0.0
    return 0.5 * difflib.SequenceMatcher(None, a, b).ratio() + 0.5 * difflib.SequenceMatcher(None, sa, sb).ratio()


def _load_learned():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "brand_aliases.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_INDEX = None


def index():
    """[(chave de som, nº de palavras, nome)] para todas as formas conhecidas."""
    global _INDEX
    if _INDEX is None:
        learned = _load_learned()
        items = []
        for name, _url, extra in BRANDS:
            forms = {name, *extra, *learned.get(name, [])}
            for f in forms:
                toks = normalize(f)
                if toks:
                    items.append((key(toks), len(toks), name))
        _INDEX = items
    return _INDEX


def url_of(name):
    return next((u for n, u, _ in BRANDS if n == name), None)


def find(tokens, threshold=0.82):
    """Melhor marca para uma sequência de palavras: (nome, nota)."""
    k = key(tokens)
    if len(k) <= 5:  # palavras curtas ("três", "que") só viram marca se o som for quase idêntico
        threshold = max(threshold, 0.93)
    best, score = None, 0.0
    for bk, _n, name in index():
        s = similarity(k, bk)
        if s > score:
            best, score = name, s
    return (best, score) if score >= threshold else (None, score)


def canonicalize(text, threshold=0.82):
    """Troca na frase os trechos que soam como uma marca pelo nome certo.

    'abre o néti fliques' -> ('abre o netflix', ['Netflix'])
    """
    toks = normalize(text)
    out, found, i = [], [], 0
    while i < len(toks):
        if toks[i] in FILLERS:
            out.append(toks[i])
            i += 1
            continue
        hit = None
        for n in (4, 3, 2, 1):  # trechos maiores primeiro ("disney plus" antes de "disney")
            win = toks[i:i + n]
            if i + n > len(toks) or any(t in FILLERS or t in VERBS for t in win):
                continue
            name, s = find(toks[i:i + n], threshold)
            if name and (hit is None or s > hit[1] + 0.02):
                hit = (name, s, n)
        if hit:
            out.extend(normalize(hit[0]))
            found.append(hit[0])
            i += hit[2]
        else:
            out.append(toks[i])
            i += 1
    return " ".join(out), found
