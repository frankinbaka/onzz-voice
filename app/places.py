"""Pastas e telas do Windows: "abre a pasta downloads", "abre as configurações de som"."""
import os
import re
import string

from . import brands

# (nome falado, formas extras, como abrir)
PLACES = [
    ("Downloads", ["downloads", "download", "baixados", "transferencias", "meus downloads", "da unlouds"],
     "shell:Downloads"),
    ("Documentos", ["documentos", "meus documentos", "documents"], "shell:Personal"),
    ("Imagens", ["imagens", "fotos do pc", "minhas imagens", "pictures"], "shell:My Pictures"),
    ("Músicas", ["musicas", "minhas musicas", "music"], "shell:My Music"),
    ("Vídeos", ["videos", "meus videos"], "shell:My Video"),
    ("Área de Trabalho", ["area de trabalho", "desktop", "tela inicial"], "shell:Desktop"),
    ("Lixeira", ["lixeira", "lixo"], "shell:RecycleBinFolder"),
    ("Este Computador", ["este computador", "meu computador", "meus discos", "explorador de arquivos",
                         "gerenciador de arquivos", "explorer"], "shell:MyComputerFolder"),
    ("pasta do usuário", ["pasta do usuario", "minha pasta", "pasta pessoal"], "shell:Profile"),
    ("pasta de inicialização", ["inicializacao", "pasta de inicializacao", "startup"], "shell:Startup"),
    ("AppData", ["appdata", "app data"], "shell:AppData"),
    ("o navegador", ["internet", "navegador", "a internet"], "https://www.google.com"),
    ("Configurações", ["configuracoes", "configuracao", "ajustes", "settings"], "ms-settings:"),
    ("Configurações de som", ["som", "audio", "configuracoes de som", "saida de som"], "ms-settings:sound"),
    ("Configurações de Wi-Fi", ["wifi", "wi fi", "rede", "configuracoes de rede", "configuracoes de internet"],
     "ms-settings:network-wifi"),
    ("Configurações de Bluetooth", ["bluetooth", "blutufe", "dispositivos"], "ms-settings:bluetooth"),
    ("Configurações de tela", ["tela", "monitor", "resolucao", "configuracoes de video", "brilho"],
     "ms-settings:display"),
    ("Windows Update", ["windows update", "atualizacao", "atualizacoes", "atualizar o windows"],
     "ms-settings:windowsupdate"),
    ("Aplicativos instalados", ["aplicativos", "programas instalados", "desinstalar programas", "apps"],
     "ms-settings:appsfeatures"),
    ("Papel de parede", ["papel de parede", "plano de fundo", "wallpaper do windows", "personalizacao"],
     "ms-settings:personalization-background"),
    ("Mouse", ["mouse", "configuracoes do mouse"], "ms-settings:mousetouchpad"),
    ("Teclado", ["teclado", "idioma do teclado"], "ms-settings:keyboard"),
    ("Data e hora", ["data e hora", "relogio", "horario"], "ms-settings:dateandtime"),
    ("Armazenamento", ["armazenamento", "espaco em disco", "limpeza"], "ms-settings:storagesense"),
    ("Energia", ["energia", "bateria", "suspensao"], "ms-settings:powersleep"),
    ("Notificações", ["notificacoes", "nao perturbe"], "ms-settings:notifications"),
    ("Apps padrão", ["apps padrao", "navegador padrao", "programas padrao"], "ms-settings:defaultapps"),
    ("Privacidade", ["privacidade", "permissoes", "microfone do windows"], "ms-settings:privacy"),
    ("Contas", ["contas", "minha conta", "senha do windows"], "ms-settings:yourinfo"),
    ("Impressoras", ["impressora", "impressoras"], "ms-settings:printers"),
    ("Painel de Controle", ["painel de controle", "painel"], "control"),
    ("Gerenciador de Tarefas", ["gerenciador de tarefas", "task manager", "tarefas"], "taskmgr"),
    ("Prompt de Comando", ["prompt de comando", "cmd", "terminal"], "cmd"),
    ("PowerShell", ["powershell", "power shell"], "powershell"),
    ("Gerenciador de Dispositivos", ["gerenciador de dispositivos", "drivers"], "devmgmt.msc"),
    ("Informações do sistema", ["informacoes do sistema", "msinfo"], "msinfo32"),
    ("Limpeza de disco", ["limpeza de disco", "limpar disco"], "cleanmgr"),
    ("Captura de tela", ["captura de tela", "print", "ferramenta de captura", "recorte"], "ms-screenclip:"),
]

DROP = brands.FILLERS | {"pasta", "pastas", "minha", "meus", "minhas", "as", "tela", "janela"}


def _tokens(text):
    return [t for t in brands.normalize(text) if t not in brands.FILLERS]


def match(target):
    """target: palavras do pedido (já normalizadas). Devolve (nome, como abrir) ou None."""
    toks = [t for t in target if t]
    if not toks:
        return None
    # "disco c", "unidade d"
    for i, t in enumerate(toks[:-1]):
        if t in ("disco", "unidade", "hd", "ssd") and len(toks[i + 1]) == 1 and toks[i + 1] in string.ascii_lowercase:
            letter = toks[i + 1].upper()
            if os.path.exists(f"{letter}:\\"):
                return f"disco {letter}", f"{letter}:\\"
    core = [t for t in toks if t not in DROP] or toks
    tk = brands.key(core)
    best, score = None, 0.0
    for name, forms, target_cmd in PLACES:
        for f in [name, *forms]:
            ft = [t for t in _tokens(f) if t not in DROP] or _tokens(f)
            s = brands.similarity(tk, brands.key(ft))
            if s > score:
                best, score = (name, target_cmd), s
    return best if score >= 0.86 else None


def open_place(cmd):
    if re.match(r"^[a-z-]+:", cmd) or os.path.exists(cmd):  # shell:, ms-settings:, C:\
        os.startfile(cmd)
    else:
        import subprocess
        subprocess.Popen(cmd, shell=True)
