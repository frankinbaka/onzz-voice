"""Leitura de temperatura: MSI Afterburner, nvidia-smi e LibreHardwareMonitor."""
import ctypes
import json
import struct
import subprocess
from ctypes import wintypes

NO_WINDOW = 0x08000000


def _afterburner():
    """Lê a memória compartilhada do Afterburner (MAHMSharedMemory)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenFileMappingW.restype = wintypes.HANDLE
    k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k32.MapViewOfFile.restype = ctypes.c_void_p
    k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.DWORD, ctypes.c_size_t]
    k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.OpenFileMappingW(0x0004, False, "MAHMSharedMemory")
    if not h:
        return {}
    out = {}
    try:
        view = k32.MapViewOfFile(h, 0x0004, 0, 0, 0)
        if not view:
            return {}
        try:
            sig, _ver, hsize, n, esize = struct.unpack("<5I", ctypes.string_at(view, 20))
            if sig != 0x4D41484D or n > 1000:  # 'MAHM'
                return {}
            data = ctypes.string_at(view, hsize + n * esize)
            for i in range(n):
                off = hsize + i * esize
                name = data[off:off + 260].split(b"\0")[0].decode("latin-1").lower()
                value = struct.unpack("<f", data[off + 1300:off + 1304])[0]
                if "temperature" not in name or not (0 < value < 150):
                    continue
                if name.startswith("gpu") and "gpu" not in out:
                    out["gpu"] = value
                elif name.startswith("cpu") and "cpu" not in out:
                    out["cpu"] = value
        finally:
            k32.UnmapViewOfFile(view)
    finally:
        k32.CloseHandle(h)
    return out


def _nvidia():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW)
        return {"gpu": float(r.stdout.strip().splitlines()[0])}
    except Exception:
        return {}


def _wmi():
    ps = ("$s=Get-CimInstance -Namespace root/LibreHardwareMonitor -ClassName Sensor -EA SilentlyContinue;"
          "if(-not $s){$s=Get-CimInstance -Namespace root/OpenHardwareMonitor -ClassName Sensor -EA SilentlyContinue};"
          "$s | ?{$_.SensorType -eq 'Temperature'} | select Name,Value,Parent | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                           text=True, timeout=8, creationflags=NO_WINDOW)
        items = json.loads(r.stdout or "[]")
        items = [items] if isinstance(items, dict) else items
    except Exception:
        return {}
    out = {}
    for it in items:
        parent, name, val = str(it.get("Parent", "")).lower(), str(it.get("Name", "")).lower(), it.get("Value")
        if not val:
            continue
        if "cpu" in parent and "cpu" not in out and ("package" in name or "tctl" in name or "core" in name):
            out["cpu"] = float(val)
        elif ("gpu" in parent or "nvidia" in parent or "amd" in parent) and "gpu" not in out and "core" in name:
            out["gpu"] = float(val)
    return out


def read_temperatures():
    temps = _afterburner()
    for source in (_nvidia, _wmi):
        if "cpu" in temps and "gpu" in temps:
            break
        for k, v in source().items():
            temps.setdefault(k, v)
    return temps


def describe(temps):
    if not temps:
        return ("Não consegui ler a temperatura. Deixe o MSI Afterburner aberto com o "
                "monitoramento ligado, ou abra o LibreHardwareMonitor.")
    parts = []
    if "cpu" in temps:
        parts.append(f"processador a {round(temps['cpu'])} graus")
    if "gpu" in temps:
        parts.append(f"placa de vídeo a {round(temps['gpu'])} graus")
    return "Temperatura: " + " e ".join(parts)


# ------------------------------------------------------------- memória e processador
class _MEM(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + \
               [(n, ctypes.c_ulonglong) for n in ("total", "avail", "tpf", "apf", "tv", "av", "aev")]


def ram():
    m = _MEM()
    m.dwLength = ctypes.sizeof(_MEM)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    gb = 1024 ** 3
    return (m.total - m.avail) / gb, m.total / gb, m.dwMemoryLoad


def _times():
    idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    v = lambda ft: (ft.dwHighDateTime << 32) | ft.dwLowDateTime
    return v(idle), v(kernel), v(user)


def cpu_percent(interval=0.6):
    import time
    i1, k1, u1 = _times()
    time.sleep(interval)
    i2, k2, u2 = _times()
    total = (k2 - k1) + (u2 - u1)
    return max(0.0, min(100.0, 100.0 * (1 - (i2 - i1) / total))) if total else 0.0


def _num(x):
    return f"{x:.1f}".replace(".", ",").replace(",0", "")


def describe_ram():
    used, total, pct = ram()
    return f"Sua memória RAM está usando {_num(used)} de {round(total)} gigas, {pct} por cento"


def describe_cpu():
    return f"O processador está em {round(cpu_percent())} por cento de uso"