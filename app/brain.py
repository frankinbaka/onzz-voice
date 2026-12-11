"""Cérebro de IA local e gratuito (Qwen 2.5 via llama.cpp, roda offline no próprio PC).

Entra quando nenhum comando ou pedido genérico resolveu: recebe a pergunta e um retrato do
PC naquele momento, e devolve uma resposta curta para falar ou uma ação para executar.
"""
import datetime
import json
import os
import threading
import urllib.request

from . import actions, config, pcinfo

MODELS = {
    "3b": ("Esperto (~2 GB)", "Qwen/Qwen2.5-3B-Instruct-GGUF", "qwen2.5-3b-instruct-q4_k_m.gguf"),
    "1.5b": ("Rápido (~1 GB)", "Qwen/Qwen2.5-1.5B-Instruct-GGUF", "qwen2.5-1.5b-instruct-q4_k_m.gguf"),
}

SYSTEM = """Você é o ONZZ Voice, um assistente de voz que controla um PC com Windows. Responda SEMPRE em \
português do Brasil, em no máximo duas frases curtas, porque a resposta será falada em voz alta.
Você recebe um retrato atual do PC e o pedido do usuário. Preencha:
- "acao": uma de responder, abrir, pesquisar, fechar, anotar, sistema.
  responder = perguntas, conversa, curiosidades, contas, conselhos (use os dados do retrato do PC).
  abrir = abrir programa, site ou pasta. fechar = fechar programa aberto. pesquisar = buscar algo num site.
  anotar = escrever um texto no Bloco de Notas. sistema = volume, bloquear tela, suspender.
- "programa": nome do programa, site ou pasta para abrir ou fechar (ex.: "discord", "downloads").
- "busca": o que pesquisar (ex.: "músicas da Legião Urbana").
- "site": onde pesquisar (ex.: "youtube"); vazio = Google.
- "texto": o texto exato a anotar.
- "funcao": para sistema, uma de volume_up, volume_down, mute, lock, sleep.
- "resposta": a frase que será falada.
Deixe vazios os campos que não se aplicam.
Se o usuário só PERGUNTA ("qual programa eu deveria fechar?"), a acao é responder: aconselhe, não execute.
Nunca invente dados do PC que não estejam no retrato. Se não souber, diga que não sabe."""

FIELDS = ["acao", "programa", "busca", "site", "texto", "funcao", "resposta"]
SCHEMA = {
    "type": "object",
    "properties": {f: {"type": "string"} for f in FIELDS},
    "required": FIELDS,
}
SCHEMA["properties"]["acao"] = {"type": "string",
                                "enum": ["responder", "abrir", "pesquisar", "fechar", "anotar", "sistema"]}
SAFE_SYSTEM = {"volume_up", "volume_down", "mute", "lock", "sleep"}
CLOSE_WORDS = {"fecha", "fechar", "feche", "encerra", "encerrar", "mata", "finaliza", "finalizar", "sai", "sair"}
# a IA pequena às vezes inventa ações; cada ação só roda se o pedido tiver uma palavra que combine com ela
EVIDENCE = {
    "abrir": {"abre", "abrir", "abra", "abri", "abro", "inicia", "iniciar", "executa", "roda", "entra", "entrar",
              "liga", "ligar", "mostra", "mostrar", "acessa", "acessar", "vai", "programa", "site", "pasta"},
    "pesquisar": {"pesquisa", "pesquisar", "pesquise", "procura", "procurar", "busca", "buscar", "coloca", "colocar",
                  "toca", "tocar", "bota", "botar", "poe", "assistir", "ouvir", "youtube", "google", "video", "musica"},
    "fechar": CLOSE_WORDS,
    "anotar": {"anota", "anotar", "anote", "escreve", "escrever", "escreva", "lembrete", "nota", "notas"},
    "sistema": {"volume", "som", "mudo", "silencio", "aumenta", "abaixa", "diminui", "bloqueia", "bloquear",
                "trava", "travar", "suspende", "suspender", "dormir", "hibernar"},
}
EMPTY = {"", "nao aplicavel", "n/a", "nenhum", "nenhuma", "vazio", "-", "none", "null"}


def model_file(size):
    return os.path.join(config.MODELS_DIR, MODELS[size][2])


def is_installed(size):
    return size in MODELS and os.path.isfile(model_file(size))


def download(size, progress=None):
    os.makedirs(config.MODELS_DIR, exist_ok=True)
    _label, repo, fname = MODELS[size]
    dest = model_file(size)
    tmp = dest + ".part"
    url = f"https://huggingface.co/{repo}/resolve/main/{fname}"
    with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as out:
        total, done = int(r.headers.get("Content-Length", 0)) or 1, 0
        while chunk := r.read(4 * 1024 * 1024):
            out.write(chunk)
            done += len(chunk)
            if progress:
                progress(int(done * 100 / total))
    os.replace(tmp, dest)
    return dest


_pre = {"t": 0.0, "text": None, "thread": None}


def prefetch():
    """Começa a montar o retrato do PC já ao ouvir o nome (fica pronto enquanto o pedido é transcrito)."""
    import time
    th = _pre["thread"]
    if th and th.is_alive() or time.time() - _pre["t"] < 8:
        return

    def work():
        _pre["text"] = snapshot()
        _pre["t"] = time.time()
    _pre["thread"] = threading.Thread(target=work, daemon=True)
    _pre["thread"].start()


def fresh_snapshot():
    import time
    th = _pre["thread"]
    if th and th.is_alive():
        th.join(6)
    if _pre["text"] and time.time() - _pre["t"] < 20:
        return _pre["text"]
    return snapshot()


def snapshot():
    """Retrato do PC agora, em texto curto."""
    parts = [f"Data e hora: {datetime.datetime.now():%d/%m/%Y %H:%M}"]
    from concurrent.futures import ThreadPoolExecutor
    fns = (pcinfo.windows_info, pcinfo.summary, pcinfo.top_ram, pcinfo.top_cpu, pcinfo.disks,
           pcinfo.open_apps_text, pcinfo.uptime)

    def safe(fn):
        try:
            return fn()
        except Exception:
            return ""
    with ThreadPoolExecutor(len(fns)) as ex:  # tudo ao mesmo tempo: leva o tempo do mais lento
        parts += [r for r in ex.map(safe, fns) if r]
    return "\n".join(parts)


def engine_dir():
    """Motor oficial do llama.cpp (escolhe sozinho a versão certa do processador e usa a placa de vídeo)."""
    return config.resource_path("engine")


_job = None


def _tie_to_app(proc):
    """Coloca o motor num "Job" do Windows: se o app fechar ou travar, o motor fecha junto."""
    global _job
    try:
        import win32api
        import win32con
        import win32job
        if _job is None:
            _job = win32job.CreateJobObject(None, "")
            info = win32job.QueryInformationJobObject(_job, win32job.JobObjectExtendedLimitInformation)
            info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(_job, win32job.JobObjectExtendedLimitInformation, info)
        h = win32api.OpenProcess(win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, proc.pid)
        win32job.AssignProcessToJobObject(_job, h)
    except Exception:
        pass


class Brain:
    """Roda o llama-server do llama.cpp como processo filho, só em 127.0.0.1."""

    def __init__(self, port=8765):
        self.proc = None
        self.size = None
        self.port = port
        self._lock = threading.Lock()

    def _url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def _healthy(self):
        try:
            with urllib.request.urlopen(self._url("/health"), timeout=2) as r:
                return json.loads(r.read()).get("status") == "ok"
        except Exception:
            return False

    def ready_for(self, cfg, wait=120):
        import subprocess
        import time
        size = cfg.get("brain", "3b")
        if not cfg.get("brain_enabled", True) or size not in MODELS or not is_installed(size):
            return False
        with self._lock:
            if self.size != size or not self.proc or self.proc.poll() is not None:
                self.stop()
                exe = os.path.join(engine_dir(), "llama-server.exe")
                self.proc = subprocess.Popen(
                    [exe, "-m", model_file(size), "--host", "127.0.0.1", "--port", str(self.port),
                     "-c", "4096", "-ngl", "99", "--no-webui"],
                    cwd=engine_dir(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=0x08000000)  # sem janela de console
                _tie_to_app(self.proc)
                self.size = size
            end = time.time() + wait
            while time.time() < end:
                if self._healthy():
                    return True
                if self.proc.poll() is not None:
                    self.size = None
                    return False
                time.sleep(0.5)
        return False

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.proc, self.size = None, None

    def think(self, question, cfg):
        """Devolve {"acao", "alvo", "site", "resposta"}."""
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Retrato do PC:\n{fresh_snapshot()}\n\nPedido do usuário: {question}"}]
        body = json.dumps({"messages": msgs, "max_tokens": 160, "temperature": 0.3,
                           "response_format": {"type": "json_object", "schema": SCHEMA}}).encode()
        req = urllib.request.Request(self._url("/v1/chat/completions"), body,
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.loads(r.read())
        try:
            return json.loads(out["choices"][0]["message"]["content"])
        except (ValueError, KeyError, IndexError):
            return {"acao": "responder", "resposta": "Desculpe, não consegui pensar numa resposta."}


def execute(plan, cfg, question=""):
    """Executa a ação escolhida pela IA e devolve o que falar."""
    from . import brands, launcher
    def get(k):
        v = (plan.get(k) or "").strip()
        return "" if " ".join(brands.normalize(v)) in EMPTY else v
    acao, resposta = get("acao"), get("resposta")
    words = set(brands.normalize(question))
    if acao in EVIDENCE and not words & EVIDENCE[acao]:
        return resposta or "Não entendi"
    try:
        if acao == "abrir" and get("programa"):
            return launcher.handle(f"abrir {get('programa')}", cfg) or resposta
        if acao == "pesquisar" and get("busca"):
            site = get("site")
            return launcher.handle(f"pesquisar {get('busca')}" + (f" no {site}" if site else ""), cfg) or resposta
        # fechar só quando a pessoa pediu com essas palavras (a IA às vezes confunde conselho com ordem)
        if acao == "fechar" and get("programa"):
            return launcher.handle(f"fechar {get('programa')}", cfg) or resposta
        if acao == "anotar" and get("texto"):
            return actions.run_action({"type": "note", "value": "notepad"}, cfg, f"anota {get('texto')}") or resposta
        if acao == "sistema" and get("funcao") in SAFE_SYSTEM:
            return actions.run_action({"type": "system", "value": get("funcao")}, cfg) or resposta
    except Exception as e:
        return f"Tentei, mas deu erro: {e}"
    return resposta or "Não entendi"
