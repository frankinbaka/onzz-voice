"""Informações do PC respondidas em frases faladas."""
import os
import platform
import socket
import subprocess
import time
import winreg

import psutil

from . import sensors

NO_WINDOW = 0x08000000

FRIENDLY = {
    "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "opera": "Opera", "discord": "Discord",
    "code": "VS Code", "explorer": "Explorador de Arquivos", "msmpeng": "Windows Defender",
    "steam": "Steam", "steamwebhelper": "Steam", "spotify": "Spotify", "obs64": "OBS", "capcut": "CapCut",
    "dwm": "Gerenciador de Janelas do Windows", "svchost": "serviços do Windows", "claude": "Claude",
    "memory compression": "compressão de memória do Windows", "searchhost": "pesquisa do Windows",
    "nvcontainer": "NVIDIA", "nvidia broadcast": "NVIDIA Broadcast", "msiafterburner": "Afterburner",
    "onzzvoice": "ONZZ Voice", "python": "Python", "pythonw": "Python", "slack": "Slack",
    "whatsapp": "WhatsApp", "telegram": "Telegram", "vlc": "VLC", "wallpaper64": "Wallpaper Engine",
    "wallpaper32": "Wallpaper Engine", "lghub": "Logitech G HUB", "lghub_agent": "Logitech G HUB",
    "riotclientservices": "Riot Client", "epicgameslauncher": "Epic Games", "llama-server": "Cérebro de IA do ONZZ Voice", "mbamservice": "Malwarebytes",
    "mbam": "Malwarebytes", "nvidia overlay": "NVIDIA", "opera_gx": "Opera GX",
}


def _num(x):
    return f"{x:.1f}".replace(".", ",").replace(",0", "")


def _size(b):
    gb = b / 1024 ** 3
    return f"{_num(gb)} gigas" if gb >= 1 else f"{round(b / 1024 ** 2)} megas"


def friendly(name):
    base = name.lower().removesuffix(".exe")
    return FRIENDLY.get(base, base.capitalize())


def _by_app(attr):
    totals = {}
    for p in psutil.process_iter(["name", attr]):
        try:
            v = p.info[attr]
            if v is None:
                continue
            v = v.rss if attr == "memory_info" else v
            n = friendly(p.info["name"] or "?")
            totals[n] = totals.get(n, 0) + v
        except (psutil.Error, AttributeError):
            pass
    totals.pop("System idle process", None)
    totals.pop("Idle", None)
    return sorted(totals.items(), key=lambda kv: -kv[1])


def top_ram(n=3):
    items = _by_app("memory_info")[:n]
    parts = [f"{name} com {_size(v)}" for name, v in items]
    return "O que mais usa memória agora: " + ", ".join(parts[:-1]) + f" e {parts[-1]}"


def top_cpu(n=3):
    procs = list(psutil.process_iter(["name"]))
    for p in procs:
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    time.sleep(1.0)
    totals, cores = {}, psutil.cpu_count() or 1
    for p in procs:
        try:
            name = friendly(p.info["name"] or "?")
            if name.lower() in ("system idle process", "idle"):
                continue
            totals[name] = totals.get(name, 0) + p.cpu_percent(None) / cores
        except psutil.Error:
            pass
    items = [kv for kv in sorted(totals.items(), key=lambda kv: -kv[1]) if kv[1] >= 0.5][:n]
    if not items:
        return "O processador está tranquilo, nenhum programa está pesando agora"
    return "O que mais usa o processador agora: " + ", ".join(f"{k} com {round(v)} por cento" for k, v in items)


def disks():
    parts = []
    for d in psutil.disk_partitions():
        if "fixed" not in d.opts and "rw" not in d.opts:
            continue
        try:
            u = psutil.disk_usage(d.mountpoint)
        except OSError:
            continue
        parts.append(f"disco {d.mountpoint[0]} com {_size(u.free)} livres de {_size(u.total)}")
    return "Armazenamento: " + "; ".join(parts) if parts else "Não encontrei discos"


def uptime():
    s = int(time.time() - psutil.boot_time())
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    txt = (f"{d} dias, " if d else "") + f"{h} horas e {m} minutos"
    return f"O PC está ligado há {txt}"


def windows_info():
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            name = winreg.QueryValueEx(k, "ProductName")[0]
            build = int(winreg.QueryValueEx(k, "CurrentBuildNumber")[0])
            try:
                ver = winreg.QueryValueEx(k, "DisplayVersion")[0]
            except OSError:
                ver = ""
        if build >= 22000:
            name = name.replace("Windows 10", "Windows 11")
    except OSError:
        name, ver = platform.platform(), ""
    ram = psutil.virtual_memory().total / 1024 ** 3
    cpu = platform.processor() or "processador"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            cpu = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except OSError:
        pass
    return f"Você usa {name} {ver}, com {cpu} e {round(ram)} gigas de memória RAM"


def gpu():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5,
                           creationflags=NO_WINDOW)
        name, util, used, total, temp = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        return (f"Sua placa de vídeo é a {name}: {util} por cento de uso, {_num(float(used) / 1024)} de "
                f"{_num(float(total) / 1024)} gigas de memória de vídeo e {round(float(temp))} graus")
    except Exception:
        return "Não consegui ler a placa de vídeo. Por enquanto eu leio placas NVIDIA"


def network():
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=2).close()
        online = True
    except OSError:
        online = False
    ip = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except OSError:
        pass
    status = "A internet está funcionando" if online else "Estou sem internet agora"
    return status + (f". Seu IP na rede local é {ip}" if ip else "")


def battery():
    b = psutil.sensors_battery()
    if not b:
        return "Esse PC não tem bateria, ele está ligado direto na tomada"
    return f"Bateria em {round(b.percent)} por cento" + (", carregando" if b.power_plugged else "")


def summary():
    used, total, pct = sensors.ram()
    t = sensors.read_temperatures()
    msg = f"Processador em {round(sensors.cpu_percent())} por cento, memória em {pct} por cento"
    if "cpu" in t:
        msg += f", processador a {round(t['cpu'])} graus"
    if "gpu" in t:
        msg += f", placa de vídeo a {round(t['gpu'])} graus"
    return msg


def installed_programs():
    names = set()
    roots = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
             (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
             (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
    for hive, path in roots:
        try:
            with winreg.OpenKey(hive, path) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sk:
                            n = winreg.QueryValueEx(sk, "DisplayName")[0]
                            try:
                                if winreg.QueryValueEx(sk, "SystemComponent")[0] == 1:
                                    continue
                            except OSError:
                                pass
                            names.add(n)
                    except OSError:
                        pass
        except OSError:
            pass
    return sorted(names)


def installed_count():
    return f"Você tem {len(installed_programs())} programas instalados"


def running_apps():
    """Programas com janela aberta."""
    import win32gui
    import win32process
    pids = set()

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h):
            pids.add(win32process.GetWindowThreadProcessId(h)[1])
    win32gui.EnumWindows(cb, None)
    apps = {}
    for pid in pids:
        try:
            p = psutil.Process(pid)
            if p.name().lower() not in ("textinputhost.exe", "nvidia overlay.exe", "applicationframehost.exe",
                                        "shellexperiencehost.exe", "systemsettings.exe"):
                apps[friendly(p.name())] = p.name()
        except psutil.Error:
            pass
    return apps  # nome amigável -> nome do .exe


def open_apps_text():
    apps = sorted(running_apps())
    return "Programas abertos: " + ", ".join(apps) if apps else "Não há programas abertos"


def close_app(target_tokens):
    """Fecha (de forma educada, como clicar no X) o programa aberto que soa como o pedido."""
    from . import brands
    apps = running_apps()
    if not apps or not target_tokens:
        return None
    tk = brands.key(target_tokens)
    best, score = None, 0.0
    for nice, exe in apps.items():
        for cand in (nice, exe.removesuffix(".exe")):
            s = brands.similarity(tk, brands.key(brands.normalize(cand)))
            if s > score:
                best, score = (nice, exe), s
    if not best or score < 0.8:
        return None
    if best[1].lower() in ("explorer.exe", "onzzvoice.exe", "dwm.exe", "csrss.exe", "winlogon.exe"):
        return f"Prefiro não fechar o {best[0]}"
    subprocess.run(["taskkill", "/IM", best[1]], capture_output=True, creationflags=NO_WINDOW)
    return f"Fechando o {best[0]}"


WINDOW_WORDS = {"janela", "janelas", "pasta", "aba", "tela"}


def close_window(target_tokens):
    """Fecha uma janela pelo título (ex.: a pasta "Lixeira" ou "Downloads" do Explorador)."""
    import win32con
    import win32gui
    from . import brands
    target = [t for t in target_tokens if t not in WINDOW_WORDS]
    if not target:
        return None
    tk = brands.key(target)
    best, score = None, 0.0

    def cb(h, _):
        nonlocal best, score
        title = win32gui.GetWindowText(h)
        if not win32gui.IsWindowVisible(h) or not title or title in ("Program Manager", "ONZZ Voice"):
            return
        for part in [title, *title.split(" - ")]:
            pt = brands.normalize(part)
            if not pt:
                continue
            s = 1.0 if pt == target else brands.similarity(tk, brands.key(pt))
            if s > score:
                best, score = (h, part.strip()), s
    win32gui.EnumWindows(cb, None)
    if not best or score < 0.84:
        return None
    win32gui.PostMessage(best[0], win32con.WM_CLOSE, 0, 0)
    return f"Fechando a janela {best[1]}"
