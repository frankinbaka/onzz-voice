"""Reconhecimento preciso do pedido com Whisper (offline).

O Vosk fica ouvindo o tempo todo só para achar o nome do assistente (é leve); quando você faz
um pedido, o trecho de áudio dele vai para o Whisper, que entende português misturado com nomes
em inglês ("abrir Netflix", "pesquisar no YouTube").
"""
import os
import threading

import numpy as np

from . import brands, config

SIZES = {
    "small": ("Preciso (recomendado, ~460 MB)", "Systran/faster-whisper-small"),
    "base": ("Rápido (~140 MB)", "Systran/faster-whisper-base"),
}


def model_path(size):
    return os.path.join(config.MODELS_DIR, f"whisper-{size}")


def is_installed(size):
    return size in SIZES and os.path.isfile(os.path.join(model_path(size), "model.bin"))


FILES = ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"]  # model.bin por último


def download(size, progress=None):
    """Baixa os arquivos do modelo direto (sem a API do site, que limita consultas)."""
    import shutil
    import urllib.request
    dest = model_path(size)
    os.makedirs(dest, exist_ok=True)
    # se já existe no cache do Hugging Face (ex.: em quem desenvolve), só copia
    cache = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub",
                         "models--" + SIZES[size][1].replace("/", "--"), "snapshots")
    for snap in (os.listdir(cache) if os.path.isdir(cache) else []):
        src = os.path.join(cache, snap)
        if all(os.path.isfile(os.path.join(src, f)) for f in FILES):
            for f in FILES:
                shutil.copyfile(os.path.join(src, f), os.path.join(dest, f))
            return dest
    for f in FILES:
        url = f"https://huggingface.co/{SIZES[size][1]}/resolve/main/{f}"
        tmp = os.path.join(dest, f + ".part")
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as out:
            total, done = int(r.headers.get("Content-Length", 0)) or 1, 0
            while chunk := r.read(1024 * 1024):
                out.write(chunk)
                done += len(chunk)
                if progress and f == "model.bin":
                    progress(int(done * 100 / total))
        os.replace(tmp, os.path.join(dest, f))
    return dest


class Transcriber:
    def __init__(self):
        self.model = None
        self.size = None
        self._lock = threading.Lock()

    def ready_for(self, cfg):
        size = cfg.get("asr", "small")
        if size not in SIZES or not is_installed(size):
            return False
        if self.size != size:
            with self._lock:
                from faster_whisper import WhisperModel
                threads = max(2, (os.cpu_count() or 4) - 2)
                self.model = WhisperModel(model_path(size), device="cpu", compute_type="int8", cpu_threads=threads)
                self.size = size
        return True

    @staticmethod
    def prompt(cfg):
        names = [cfg["wake_word"]] + [c["name"] for c in cfg["commands"][:20]]
        names += [n for n, _u, _x in brands.BRANDS[:50]]
        return "Pedidos ao assistente: " + ", ".join(dict.fromkeys(names)) + "."

    def transcribe(self, pcm16, cfg):
        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        with self._lock:
            segs, _ = self.model.transcribe(audio, language="pt", beam_size=1, initial_prompt=self.prompt(cfg),
                                            condition_on_previous_text=False, vad_filter=False)
            return " ".join(s.text for s in segs).strip()
