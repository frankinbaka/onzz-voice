"""Configuração do ONZZ Voice: salva em %APPDATA%\\ONZZVoice\\config.json."""
import copy
import json
import os
import sys
import uuid

APP_NAME = "ONZZ Voice"
APP_VERSION = "1.0.0"

DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ONZZVoice")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
MODELS_DIR = os.path.join(DATA_DIR, "models")

MODEL_NAME = "vosk-model-small-pt-0.3"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"


def resource_path(*parts):
    """Caminho de um arquivo em assets/, funcionando no código e no .exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)


def _cmd(name, phrases, actions, reply=""):
    return {"id": uuid.uuid4().hex[:8], "name": name, "phrases": phrases,
            "actions": actions, "reply": reply, "enabled": True}


AFTERBURNER = r"C:\Program Files (x86)\MSI Afterburner\MSIAfterburner.exe"

DEFAULT_COMMANDS = [
    _cmd("Facebook no Chrome", ["abrir facebook", "abre o facebook", "chrome no facebook", "facebook"],
         [{"type": "url", "value": "https://www.facebook.com"}], "Abrindo o Facebook"),
    _cmd("Netflix no Chrome", ["abrir netflix", "abre a netflix", "chrome na netflix", "netflix"],
         [{"type": "url", "value": "https://www.netflix.com"}], "Abrindo a Netflix"),
    _cmd("YouTube", ["abrir youtube", "abre o youtube", "youtube"],
         [{"type": "url", "value": "https://www.youtube.com"}], "Abrindo o YouTube"),
    _cmd("Google Chrome", ["abrir chrome", "abre o chrome", "abrir navegador", "abre o navegador"],
         [{"type": "url", "value": "https://www.google.com"}], "Abrindo o Chrome"),
    _cmd("Afterburner", ["abrir afterburner", "abre o afterburner", "afterburner"],
         [{"type": "program", "value": AFTERBURNER}], "Abrindo o Afterburner"),
    _cmd("Afterburner e temperatura",
         ["afterburner e veja a temperatura", "abre o afterburner e vê a temperatura",
          "afterburner temperatura"],
         [{"type": "program", "value": AFTERBURNER}, {"type": "system", "value": "temperature"}], ""),
    _cmd("Temperatura do PC", ["temperatura", "qual a temperatura", "como está a temperatura",
                               "ver temperatura"],
         [{"type": "system", "value": "temperature"}], ""),
    _cmd("Uso de memória RAM", ["memória ram", "quanto de memória ram", "quanto está consumindo de memória",
                                "uso da memória", "quanto de ram"],
         [{"type": "system", "value": "ram"}], ""),
    _cmd("Uso do processador", ["uso do processador", "porcentagem do processador", "quanto está o processador",
                                "uso da cpu"],
         [{"type": "system", "value": "cpu"}], ""),
    _cmd("Anotar no Bloco de Notas", ["bloco de notas e anota", "abre o bloco de notas e anota",
                                      "anota no bloco de notas", "bloco de notas escreve"],
         [{"type": "note", "value": "notepad"}], ""),
    _cmd("Anotar em nota autoadesiva", ["notas autoadesivas e anota", "nota autoadesiva anota",
                                        "anota num lembrete", "lembrete anota", "anota"],
         [{"type": "note", "value": "sticky"}], ""),
    _cmd("Bloco de Notas", ["abrir bloco de notas", "abre o bloco de notas", "bloco de notas"],
         [{"type": "program", "value": "notepad.exe"}], "Abrindo o Bloco de Notas"),
    _cmd("CapCut", ["abrir capcut", "abre o capcut", "capcut"],
         [{"type": "program", "value": r"%LOCALAPPDATA%\CapCut\Apps\CapCut.exe"}], "Abrindo o CapCut"),
    _cmd("O que mais usa memória", ["o que está consumindo mais memória", "o que mais usa memória",
                                    "qual programa usa mais memória", "o que está pesando na memória"],
         [{"type": "system", "value": "top_ram"}], ""),
    _cmd("O que mais usa o processador", ["o que está usando mais processador", "o que mais usa o processador",
                                          "qual programa usa mais processador", "o que mais usa cpu"],
         [{"type": "system", "value": "top_cpu"}], ""),
    _cmd("Resumo do PC", ["como está o pc", "como está o computador", "status do pc", "resumo do pc"],
         [{"type": "system", "value": "summary"}], ""),
    _cmd("Espaço nos discos", ["espaço no disco", "quanto espaço livre", "espaço livre", "armazenamento"],
         [{"type": "system", "value": "disks"}], ""),
    _cmd("Tempo ligado", ["quanto tempo o pc está ligado", "há quanto tempo está ligado", "tempo ligado"],
         [{"type": "system", "value": "uptime"}], ""),
    _cmd("Versão do Windows", ["qual a versão do windows", "versão do windows", "informações do sistema",
                               "qual o meu processador", "configuração do pc"],
         [{"type": "system", "value": "windows"}], ""),
    _cmd("Placa de vídeo", ["placa de vídeo", "uso da placa de vídeo", "qual a minha placa de vídeo"],
         [{"type": "system", "value": "gpu"}], ""),
    _cmd("Internet", ["a internet está funcionando", "como está a internet", "qual o meu ip", "tenho internet"],
         [{"type": "system", "value": "network"}], ""),
    _cmd("Bateria", ["bateria", "quanto de bateria"], [{"type": "system", "value": "battery"}], ""),
    _cmd("Programas instalados", ["quantos programas tenho instalados", "programas instalados"],
         [{"type": "system", "value": "programs"}], ""),
    _cmd("Programas abertos", ["quais programas estão abertos", "programas abertos", "o que está aberto"],
         [{"type": "system", "value": "open_apps"}], ""),
    _cmd("Que horas são", ["que horas são", "horas", "me fala as horas"],
         [{"type": "system", "value": "time"}], ""),
    _cmd("Aumentar volume", ["aumentar volume", "aumenta o volume", "mais volume"],
         [{"type": "system", "value": "volume_up"}], ""),
    _cmd("Diminuir volume", ["diminuir volume", "diminui o volume", "abaixa o volume", "menos volume"],
         [{"type": "system", "value": "volume_down"}], ""),
    _cmd("Mudo", ["mudo", "silencio", "tirar som"], [{"type": "system", "value": "mute"}], ""),
    _cmd("Bloquear PC", ["bloquear", "bloqueia o computador", "bloquear tela"],
         [{"type": "system", "value": "lock"}], "Bloqueando"),
    _cmd("Desligar PC", ["desligar", "desliga o computador", "desligar computador"],
         [{"type": "system", "value": "shutdown"}],
         "Desligando em trinta segundos. Diga cancelar desligamento para cancelar"),
    _cmd("Cancelar desligamento", ["cancelar desligamento", "cancela o desligamento", "não desliga"],
         [{"type": "system", "value": "cancel_shutdown"}], "Desligamento cancelado"),
]

DEFAULTS_VERSION = 3  # suba quando adicionar comandos padrão novos

VOICES = [  # vozes de IA (Microsoft neural, precisam de internet); offline usa a voz do Windows
    ("edge:pt-BR-FranciscaNeural", "IA · Francisca (feminina)"),
    ("edge:pt-BR-AntonioNeural", "IA · Antônio (masculina)"),
    ("edge:pt-BR-ThalitaMultilingualNeural", "IA · Thalita (feminina)"),
]

DEFAULT_CONFIG = {
    "defaults_version": DEFAULTS_VERSION,
    "wake_word": "pc",
    "wake_aliases": ["pê cê", "pé cê", "pê ce", "p c"],
    "mic_device": None,
    "voice": "edge:pt-BR-FranciscaNeural",
    "speak_replies": True,
    "greeting": "Oi, como posso ajudar?",
    "asr": "small",
    "brain": "3b",
    "brain_enabled": True,
    "precise_mode": False,
    "browser": "chrome",
    "start_with_windows": False,
    "start_minimized": False,
    "model_path": "",
    "commands": DEFAULT_COMMANDS,
}


def load():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        cfg.update(saved)
        if saved.get("defaults_version", 1) < DEFAULTS_VERSION:  # traz comandos padrão novos
            names = {c["name"] for c in cfg["commands"]}
            cfg["commands"] += [copy.deepcopy(c) for c in DEFAULT_COMMANDS if c["name"] not in names]
            cfg["defaults_version"] = DEFAULTS_VERSION
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)


def model_dir(cfg):
    """Pasta do modelo de voz, se existir."""
    for p in (cfg.get("model_path"), os.path.join(MODELS_DIR, MODEL_NAME)):
        if p and (os.path.isdir(os.path.join(p, "am"))
                  or os.path.isfile(os.path.join(p, "final.mdl"))
                  or os.path.isfile(os.path.join(p, "conf", "model.conf"))):
            return p
    return None


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def set_autostart(enabled):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}" --tray'
            else:
                main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
                cmd = f'"{sys.executable.replace("python.exe", "pythonw.exe")}" "{main}" --tray'
            winreg.SetValueEx(k, "ONZZVoice", 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, "ONZZVoice")
            except FileNotFoundError:
                pass
