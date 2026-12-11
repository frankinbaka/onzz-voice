"""Executa as ações de um comando. Cada ação devolve um texto (ou "") para falar."""
import ctypes
import datetime
import os
import shutil
import subprocess
import time
import webbrowser

from . import pcinfo, sensors

ACTION_TYPES = {
    "url": "Abrir site",
    "program": "Abrir programa",
    "folder": "Abrir pasta",
    "system": "Função do sistema",
    "note": "Anotar o que eu ditar",
}

NOTE_TARGETS = {"notepad": "Bloco de Notas", "sticky": "Notas Autoadesivas", "active": "Janela que estiver aberta"}

DICTATION_WORDS = {"anote", "anota", "anotar", "escreve", "escreva", "escrever", "digita", "digite", "digitar"}

SYSTEM_ACTIONS = {
    "temperature": "Falar a temperatura do PC",
    "ram": "Falar o uso de memória RAM",
    "top_ram": "Falar o que mais usa memória",
    "top_cpu": "Falar o que mais usa o processador",
    "summary": "Resumo do PC (uso e temperatura)",
    "disks": "Falar o espaço livre nos discos",
    "uptime": "Falar há quanto tempo o PC está ligado",
    "windows": "Falar a versão do Windows e o hardware",
    "gpu": "Falar dados da placa de vídeo",
    "network": "Falar se a internet está funcionando",
    "battery": "Falar a bateria",
    "programs": "Falar quantos programas estão instalados",
    "open_apps": "Falar os programas abertos",
    "cpu": "Falar o uso do processador",
    "time": "Falar as horas",
    "volume_up": "Aumentar volume",
    "volume_down": "Diminuir volume",
    "mute": "Mudo / tirar mudo",
    "lock": "Bloquear o PC",
    "sleep": "Suspender o PC",
    "shutdown": "Desligar em 30 segundos",
    "restart": "Reiniciar em 30 segundos",
    "cancel_shutdown": "Cancelar desligamento",
}

CHROME_PATHS = [
    os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
    os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
]

NO_WINDOW = 0x08000000


def chrome_path():
    return next((p for p in CHROME_PATHS if os.path.isfile(p)), shutil.which("chrome"))


def open_url(url, browser):
    from . import launcher
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    launcher.note_url(url)
    chrome = chrome_path() if browser == "chrome" else None
    if chrome:
        subprocess.Popen([chrome, url])
    else:
        webbrowser.open(url)
    return ""


def _key(vk, times=1):
    user32 = ctypes.windll.user32
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.02)


def _system(name):
    if name == "temperature":
        return sensors.describe(sensors.read_temperatures())
    info = {"top_ram": pcinfo.top_ram, "top_cpu": pcinfo.top_cpu, "summary": pcinfo.summary,
            "disks": pcinfo.disks, "uptime": pcinfo.uptime, "windows": pcinfo.windows_info, "gpu": pcinfo.gpu,
            "network": pcinfo.network, "battery": pcinfo.battery, "programs": pcinfo.installed_count,
            "open_apps": pcinfo.open_apps_text}
    if name in info:
        return info[name]()
    if name == "ram":
        return sensors.describe_ram()
    if name == "cpu":
        return sensors.describe_cpu()
    if name == "time":
        n = datetime.datetime.now()
        return f"São {n.hour} horas e {n.minute} minutos"
    if name == "volume_up":
        _key(0xAF, 5)
    elif name == "volume_down":
        _key(0xAE, 5)
    elif name == "mute":
        _key(0xAD)
    elif name == "lock":
        ctypes.windll.user32.LockWorkStation()
    elif name == "sleep":
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
    elif name == "shutdown":
        subprocess.Popen(["shutdown", "/s", "/t", "30"], creationflags=NO_WINDOW)
    elif name == "restart":
        subprocess.Popen(["shutdown", "/r", "/t", "30"], creationflags=NO_WINDOW)
    elif name == "cancel_shutdown":
        subprocess.Popen(["shutdown", "/a"], creationflags=NO_WINDOW)
    return ""


# ------------------------------------------------------------- ditado
def extract_dictation(text):
    """'abre o bloco de notas e anota comprar pão' -> 'comprar pão'."""
    words = text.split()
    low = [w.lower() for w in words]
    idx = max((i for i, w in enumerate(low) if w in DICTATION_WORDS), default=-1)
    rest = words[idx + 1:] if idx >= 0 else []
    if rest and rest[0].lower() in ("isso", "que", "aí", "ai"):
        rest = rest[1:]
    return " ".join(rest)


def _focus_window(titles, timeout=6.0):
    import win32con
    import win32gui
    end = time.time() + timeout
    while time.time() < end:
        found = []
        win32gui.EnumWindows(lambda h, _: found.append(h) if win32gui.IsWindowVisible(h) and any(
            t in win32gui.GetWindowText(h).lower() for t in titles) else None, None)
        if found:
            h = found[0]
            _key(0x12)  # ALT: libera o Windows para trocar o foco
            win32gui.ShowWindow(h, win32con.SW_RESTORE)
            try:
                win32gui.SetForegroundWindow(h)
            except Exception:
                pass
            time.sleep(0.4)
            return True
        time.sleep(0.25)
    return False


def _paste(text):
    import win32clipboard
    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
    finally:
        win32clipboard.CloseClipboard()
    u = ctypes.windll.user32
    u.keybd_event(0x11, 0, 0, 0)
    _key(0x56)
    u.keybd_event(0x11, 0, 2, 0)


def _note(target, text):
    if not text:
        return "O que você quer que eu anote? Diga, por exemplo: anota comprar pão"
    note = text[0].upper() + text[1:]
    if target == "notepad":
        import win32gui
        import win32process
        proc = subprocess.Popen(["notepad.exe"])
        if not _focus_window(["bloco de notas", "notepad"]):
            return "Não consegui abrir o Bloco de Notas"
        # escreve direto na caixa de texto do Bloco de Notas, sem depender de foco
        found = []
        win32gui.EnumWindows(lambda h, _: found.append(h) if win32gui.GetClassName(h) == "Notepad"
                             and win32process.GetWindowThreadProcessId(h)[1] == proc.pid else None, None)
        edit = win32gui.FindWindowEx(found[0], 0, "Edit", None) if found else 0
        if edit:
            win32gui.SendMessage(edit, 0x00C2, 1, note + "\r\n")  # EM_REPLACESEL
            return "Anotado"
    elif target == "sticky":
        os.startfile(r"shell:AppsFolder\Microsoft.MicrosoftStickyNotes_8wekyb3d8bbwe!App")
        if not _focus_window(["sticky notes", "notas autoadesivas", "autoadesiv"], 8):
            return "Não consegui abrir as Notas Autoadesivas"
        u = ctypes.windll.user32
        u.keybd_event(0x11, 0, 0, 0)
        _key(0x4E)  # Ctrl+N: nova nota
        u.keybd_event(0x11, 0, 2, 0)
        time.sleep(0.9)
    _paste(note + "\n")
    return "Anotado"


def run_action(action, cfg, text=""):
    kind, value = action.get("type"), (action.get("value") or "").strip()
    if kind == "note":
        return _note(value, extract_dictation(text))
    if kind == "url":
        return open_url(value, cfg.get("browser", "chrome"))
    if kind == "program":
        if not os.path.exists(os.path.expandvars(value)) and not shutil.which(value):
            return f"Não encontrei o programa {os.path.basename(value) or value}"
        os.startfile(os.path.expandvars(value))
        time.sleep(1.5)  # dá tempo do programa abrir antes da próxima ação
        return ""
    if kind == "folder":
        os.startfile(os.path.expandvars(value))
        return ""
    if kind == "system":
        return _system(value)
    return ""


def run_command(cmd, cfg, text=""):
    """Roda todas as ações; devolve o que deve ser falado."""
    spoken = []
    if cmd.get("reply"):
        spoken.append(cmd["reply"])
    for action in cmd.get("actions", []):
        try:
            msg = run_action(action, cfg, text)
        except Exception as e:
            msg = f"Erro ao executar: {e}"
        if msg:
            spoken.append(msg)
    return ". ".join(spoken)


def describe_action(a):
    if a.get("type") == "system":
        return SYSTEM_ACTIONS.get(a.get("value"), a.get("value"))
    if a.get("type") == "note":
        return f"Anotar o que eu ditar em: {NOTE_TARGETS.get(a.get('value'), a.get('value'))}"
    return f"{ACTION_TYPES.get(a.get('type'), a.get('type'))}: {a.get('value', '')}"
