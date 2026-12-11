"""Otimização para jogos e limpeza do PC (memória, lixeira, temporários).

Os pedidos de limpeza são reconhecidos por palavras exatas (não por semelhança), para que
"abre a lixeira" nunca vire "esvazia a lixeira".
"""
import ctypes
import os
import re
import subprocess
import threading
import time
import uuid
from ctypes import wintypes

import psutil

from . import pcinfo

NO_WINDOW = 0x08000000
GB = 1024 ** 3

# ---------------------------------------------------------------- memória


def _avail():
    return psutil.virtual_memory().available


def _gb(n):
    return f"{n / GB:.1f}".replace(".", ",") + " gigas"


def _mb_or_gb(n):
    return _gb(n) if n >= 0.95 * GB else f"{max(0, n) / 1024 ** 2:.0f} megas"


def free_ram():
    """Pede a cada programa para devolver a memória que não está usando (EmptyWorkingSet)."""
    k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    before = _avail()
    for p in psutil.process_iter():
        h = k32.OpenProcess(0x0400 | 0x0100, False, p.pid)  # QUERY_INFORMATION | SET_QUOTA
        if h:
            psapi.EmptyWorkingSet(h)
            k32.CloseHandle(h)
    time.sleep(1.0)
    freed, now = _avail() - before, _avail()
    if freed < 150 * 1024 ** 2:
        return f"A memória já estava organizada. Você tem {_gb(now)} livres."
    return f"Liberei {_mb_or_gb(freed)} de memória. Agora você tem {_gb(now)} livres."

# ---------------------------------------------------------------- lixeira


class _RBInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


def recycle_info():
    info = _RBInfo(ctypes.sizeof(_RBInfo), 0, 0)
    ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
    return info.i64NumItems, info.i64Size


def empty_recycle():
    n, size = recycle_info()
    if n <= 0:
        return "A lixeira já está vazia."
    ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 1 | 2 | 4)  # sem confirmação, progresso ou som
    left, _ = recycle_info()
    if left >= n:
        return "Não consegui esvaziar a lixeira."
    itens = "1 item" if n == 1 else f"{n} itens"
    return f"Lixeira esvaziada: {itens}, {_mb_or_gb(size)} liberados."

# ---------------------------------------------------------------- lixo / temporários

DAY = 24 * 3600
BROWSERS = {  # nome do processo -> pastas de cache
    "chrome.exe": [r"%LOCALAPPDATA%\Google\Chrome\User Data\*\Cache",
                   r"%LOCALAPPDATA%\Google\Chrome\User Data\*\Code Cache",
                   r"%LOCALAPPDATA%\Google\Chrome\User Data\*\GPUCache"],
    "msedge.exe": [r"%LOCALAPPDATA%\Microsoft\Edge\User Data\*\Cache",
                   r"%LOCALAPPDATA%\Microsoft\Edge\User Data\*\Code Cache"],
    "opera.exe": [r"%LOCALAPPDATA%\Opera Software\Opera Stable\Cache",
                  r"%LOCALAPPDATA%\Opera Software\Opera GX Stable\Cache",
                  r"%APPDATA%\Opera Software\Opera Stable\Code Cache"],
    "brave.exe": [r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\*\Cache"],
}


def _categories():
    """(nome falado, pastas, idade mínima dos arquivos em segundos, navegador que precisa estar fechado)"""
    cats = [
        ("arquivos temporários", [r"%TEMP%", r"%WINDIR%\Temp"], DAY, None),
        ("relatórios de erro", [r"%LOCALAPPDATA%\CrashDumps", r"%PROGRAMDATA%\Microsoft\Windows\WER\ReportArchive",
                                r"%PROGRAMDATA%\Microsoft\Windows\WER\ReportQueue",
                                r"%LOCALAPPDATA%\Microsoft\Windows\WER\ReportArchive"], 0, None),
    ]
    for exe, dirs in BROWSERS.items():
        cats.append((f"cache do {pcinfo.friendly(exe)}", dirs, 0, exe))
    return cats


def _expand(patterns):
    import glob
    out = []
    for p in patterns:
        out += [d for d in glob.glob(os.path.expandvars(p)) if os.path.isdir(d)]
    return out


def _walk(dirs, min_age, delete=False):
    now, total, files = time.time(), 0, 0
    for d in dirs:
        for root, subdirs, names in os.walk(d, topdown=False):
            for n in names:
                f = os.path.join(root, n)
                try:
                    st = os.stat(f)
                    if now - st.st_mtime < min_age:
                        continue
                    if delete:
                        os.remove(f)
                    total += st.st_size
                    files += 1
                except OSError:
                    pass  # em uso ou sem permissão: fica
            if delete and root != d:
                try:
                    os.rmdir(root)  # só apaga pasta vazia
                except OSError:
                    pass
    return total, files


def _running():
    return {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}


def scan_junk():
    running, found, skipped = _running(), [], []
    for name, pats, age, exe in _categories():
        size, _ = _walk(_expand(pats), age)
        if exe and exe in running and size:
            skipped.append(name)
            continue
        if size >= 1024 ** 2:
            found.append((name, size))
    return found, skipped


def junk_report():
    found, skipped = scan_junk()
    rb_n, rb_size = recycle_info()
    parts = [f"{n} com {_mb_or_gb(s)}" for n, s in sorted(found, key=lambda x: -x[1])]
    total = sum(s for _, s in found)
    if not parts:
        msg = "Não achei lixo para limpar."
    else:
        msg = f"Dá para limpar {_mb_or_gb(total)}: " + ", ".join(parts) + ". Diga “limpa os temporários”."
    if rb_n > 0:
        msg += f" A lixeira tem {_mb_or_gb(rb_size)}."
    if skipped:
        msg += " O cache de navegadores abertos fica para quando estiverem fechados."
    return msg


def clean_junk():
    running, freed, skipped = _running(), 0, []
    for name, pats, age, exe in _categories():
        if exe and exe in running:
            if _walk(_expand(pats), age)[0]:
                skipped.append(pcinfo.friendly(exe))
            continue
        freed += _walk(_expand(pats), age, delete=True)[0]
    msg = (f"Limpeza feita: {_mb_or_gb(freed)} liberados." if freed >= 1024 ** 2
           else "Já estava limpo, quase nada para apagar.")
    if skipped:
        msg += f" Não limpei o cache do {', '.join(skipped)} porque está aberto."
    return msg

# ---------------------------------------------------------------- energia e modo de jogo

PLANS = {"ultimate": "e9a42b02-d5df-448d-aa00-03f14749eb61", "high": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
         "balanced": "381b4222-f694-41f0-9685-ff5bb260df2e"}


def _powercfg(*args):
    r = subprocess.run(["powercfg", *args], capture_output=True, text=True, creationflags=NO_WINDOW)
    return r.returncode, r.stdout


def active_plan():
    _, out = _powercfg("/getactivescheme")
    m = re.search(r"([0-9a-f]{8}-[0-9a-f-]{27})", out, re.I)
    return m.group(1).lower() if m else None


def set_high_performance():
    """Devolve o plano anterior (para voltar depois) e se conseguiu trocar."""
    before = active_plan()
    _, listing = _powercfg("/list")
    for key in ("ultimate", "high"):
        if PLANS[key] in listing.lower():
            if before == PLANS[key]:
                return before, True
            code, _ = _powercfg("/setactive", PLANS[key])
            if code == 0:
                return before, True
    return before, False


def restore_plan(guid):
    if guid:
        _powercfg("/setactive", guid)


def enable_game_mode():
    import winreg
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar") as k:
            winreg.SetValueEx(k, "AutoGameModeEnabled", 0, winreg.REG_DWORD, 1)
        return True
    except OSError:
        return False


def boost_when_running(process, timeout=240):
    """Espera o jogo abrir e dá prioridade alta a ele (sem ser 'tempo real', que pode travar o PC)."""
    if not process:
        return

    def work():
        end = time.time() + timeout
        while time.time() < end:
            for p in psutil.process_iter(["name"]):
                if (p.info["name"] or "").lower() == process.lower():
                    try:
                        p.nice(psutil.HIGH_PRIORITY_CLASS)
                    except psutil.Error:
                        pass
                    return
            time.sleep(3)
    threading.Thread(target=work, daemon=True).start()

# ---------------------------------------------------------------- perfis de jogos


def profile(name, aliases, launch="", process="", close=None):
    return {"id": uuid.uuid4().hex[:8], "name": name, "aliases": aliases, "launch": launch, "process": process,
            "close": close or [], "free_ram": True, "power": True, "game_mode": True, "priority": True,
            "brain_off": True}


DEFAULT_PROFILES = [
    profile("CS2", ["cs2", "cs 2", "cs dois", "cs", "counter strike", "counter strike 2", "counter"],
            "steam://rungameid/730", "cs2.exe"),
    profile("Fortnite", ["fortnite", "fortinite", "fort nite"],
            "com.epicgames.launcher://apps/fn%3A4fe75bbc5a674f4f9b356b5c90567da5%3AFortnite?action=launch&silent=true",
            "FortniteClient-Win64-Shipping.exe"),
    profile("Minecraft", ["minecraft", "maicrafte", "mine"], "minecraft", "javaw.exe"),
]


def apply_profile(p, cfg):
    """Roda numa thread. O desligamento do cérebro de IA é feito pela tela (precisa da thread da interface)."""
    from . import launcher
    done, restore = [], cfg.setdefault("opt_restore", {})
    closed = []
    for name in p.get("close", []):
        r = pcinfo.close_app(name.lower().split())
        if r and r.startswith("Fechando"):
            closed.append(r.removeprefix("Fechando o ").strip())
    if closed:
        done.append("fechei " + ", ".join(closed))
        time.sleep(2)
    if p.get("power"):
        before, ok = set_high_performance()
        if ok:
            restore.setdefault("power", before)
            done.append("ativei o modo de alto desempenho")
    if p.get("game_mode") and enable_game_mode():
        done.append("ativei o Modo de Jogo do Windows")
    if p.get("free_ram"):
        before = _avail()
        free_ram()
        freed = _avail() - before
        if freed > 150 * 1024 ** 2:
            done.append(f"liberei {_mb_or_gb(freed)} de memória")
    if p.get("priority"):
        boost_when_running(p.get("process"))
    launch = (p.get("launch") or "").strip()
    if launch:
        try:
            if "://" in launch or os.path.exists(os.path.expandvars(launch)):
                os.startfile(os.path.expandvars(launch))
            else:
                launcher.handle(f"abrir {launch}", cfg)
            done.append(f"abrindo o {p['name']}")
        except OSError:
            done.append(f"não consegui abrir o {p['name']}")
    if not done:
        return f"O PC já estava pronto para o {p['name']}."
    return f"Pronto para o {p['name']}: " + ", ".join(done) + "."


def optimize_general(cfg):
    restore = cfg.setdefault("opt_restore", {})
    done = []
    before, ok = set_high_performance()
    if ok:
        restore.setdefault("power", before)
        done.append("ativei o alto desempenho")
    if enable_game_mode():
        done.append("o Modo de Jogo")
    msg = free_ram()
    done.append(msg[0].lower() + msg[1:].rstrip("."))
    tip = ""
    try:
        name, size = next((n, s) for n, s in pcinfo._by_app("memory_info")
                          if n.lower() not in ("onzz voice", "onzzvoice", "python", "system", "memory compression",
                                               "cérebro de ia do onzz voice"))
        if size > 1.5 * GB:
            tip = f" Se quiser mais, feche o {name}, que está usando {_gb(size)}."
    except StopIteration:
        pass
    return "Otimizado: " + ", ".join(done) + "." + tip


def restore_normal(cfg):
    r = cfg.get("opt_restore") or {}
    if not r:
        return "O PC já está no modo normal."
    restore_plan(r.get("power"))
    cfg["opt_restore"] = {}  # o cérebro de IA é religado pela tela, se estava ligado
    return "Voltei ao modo normal de energia."

# ---------------------------------------------------------------- reconhecer o pedido

CLEAN = {"limpa", "limpar", "limpe", "limpando", "esvazia", "esvaziar", "esvazie", "apaga", "apagar", "apague",
         "zera", "zerar", "exclui", "excluir", "deleta", "deletar"}
FREE = CLEAN | {"libera", "liberar", "libere", "otimiza", "otimizar", "otimize", "desafoga"}
CHECK = {"verifica", "verificar", "verifique", "analisa", "analisar", "analise", "checa", "checar", "escaneia",
         "escanear", "procura", "procurar", "quanto", "quanta", "tem", "ver", "mostra"}
JUNK = {"lixo", "lixos", "temporarios", "temporario", "temp", "cache", "sujeira", "entulho"}
OPT = {"otimiza", "otimizar", "otimize", "otimizando", "otimizacao", "acelera", "acelerar", "prepara", "preparar",
       "turbina", "turbinar"}
NORMAL = [("volta", "normal"), ("voltar", "normal"), ("modo", "normal"), ("terminei", "jogar"),
          ("parei", "jogar"), ("desotimiza",), ("desotimizar",), ("desfaz", "otimizacao")]
PROFILE_DROP = {"o", "a", "os", "as", "pc", "computador", "para", "pra", "pro", "jogar", "jogo", "de", "do", "da",
                "modo", "meu", "minha", "um", "uma", "no", "na", "e", "agora", "por", "favor", "rodar", "o", "game"}


def _match_profile(words, profiles):
    from . import brands
    rest = [w for w in words if w not in PROFILE_DROP and w not in OPT]
    if not rest:
        return None
    best, score = None, 0.0
    for p in profiles:
        for alias in [p["name"], *p.get("aliases", [])]:
            at = brands.normalize(alias)
            if " ".join(at) in " ".join(rest) and len(" ".join(at)) >= 2:
                s = 1.0
            else:
                s = brands.similarity(brands.key(rest), brands.key(at))
            if s > score:
                best, score = p, s
    return best if score >= 0.82 else None


def route(text, cfg):
    """Devolve (tipo, perfil) ou None. tipos: recycle, ram, clean, scan, profile, optimize, normal."""
    from . import matcher
    toks = matcher.normalize(text)
    words = set(toks)
    if words & {"anota", "anotar", "anote", "escreve", "escrever", "escreva", "pesquisa", "pesquisar"}:
        return None  # "anota limpar o pc amanhã" é uma anotação, não uma limpeza
    if "lixeira" in words and words & CLEAN:
        return "recycle", None
    if words & {"memoria", "ram"} and words & FREE:
        return "ram", None
    if (words & CLEAN and words & (JUNK | {"disco", "pc", "computador"})) or "faxina" in words:
        return "clean", None
    if words & CHECK and (words & JUNK or ("disco" in words and words & {"verifica", "verificar", "analisa",
                                                                           "analisar", "checa", "checar"})):
        return "scan", None
    if any(all(w in words for w in combo) for combo in NORMAL):
        return "normal", None
    if words & OPT or {"modo", "gamer"} <= words or {"modo", "jogo"} <= words:
        p = _match_profile(toks, cfg.get("game_profiles", []))
        return ("profile", p) if p else ("optimize", None)
    return None


def run(kind, prof, cfg):
    """Executa (numa thread) e devolve o que falar."""
    jobs = {"recycle": empty_recycle, "ram": free_ram, "clean": clean_junk, "scan": junk_report,
            "profile": lambda: apply_profile(prof, cfg), "optimize": lambda: optimize_general(cfg),
            "normal": lambda: restore_normal(cfg)}
    return jobs[kind]()
