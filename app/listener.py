"""Escuta o microfone com Vosk (offline) e detecta palavra de ativação + comando."""
import json
import queue
import threading
import time

import numpy as np

from . import matcher

AWAIT_SECONDS = 6


class Listener:
    """Callbacks: status(str), partial(str), heard(str), command(str), level(float)."""

    def __init__(self, speaker, **callbacks):
        self.speaker = speaker
        self.cb = callbacks
        self.cfg = None
        self.model_path = None
        self._audio = queue.Queue(maxsize=50)
        self._thread = None
        self._stop = threading.Event()
        self._reload = threading.Event()
        self.paused = False
        self._capture_cb = None

    def capture(self, callback):
        """A próxima frase ouvida vai para callback (modo livre), em vez de virar comando."""
        self._capture_cb = callback
        self._reload.set()

    def cancel_capture(self):
        if self._capture_cb:
            self._capture_cb = None
            self._reload.set()

    def _emit(self, name, *args):
        fn = self.cb.get(name)
        if fn:
            fn(*args)

    def start(self, cfg, model_path):
        self.cfg, self.model_path = cfg, model_path
        if self._thread and self._thread.is_alive():
            self._reload.set()
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _make_recognizer(self, model):
        import vosk
        if self.cfg.get("precise_mode") and not self._capture_cb:
            grammar = json.dumps(matcher.vocabulary(self.cfg) + ["[unk]"], ensure_ascii=False)
            return vosk.KaldiRecognizer(model, 16000, grammar)
        return vosk.KaldiRecognizer(model, 16000)

    def _callback(self, indata, frames, t, status):
        try:
            self._audio.put_nowait(bytes(indata))
        except queue.Full:
            pass

    def _run(self):
        import sounddevice as sd
        import vosk
        vosk.SetLogLevel(-1)
        self._emit("status", "loading")
        try:
            model = vosk.Model(self.model_path)
        except Exception as e:
            self._emit("status", f"error:Não consegui carregar o modelo de voz ({e})")
            return
        while not self._stop.is_set():
            self._reload.clear()
            rec = self._make_recognizer(model)
            wake_words = [self.cfg["wake_word"], *self.cfg.get("wake_aliases", [])]
            try:
                stream = sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16", channels=1,
                                           device=self.cfg.get("mic_device"), callback=self._callback)
            except Exception as e:
                self._emit("status", f"error:Microfone indisponível ({e})")
                if self._stop.wait(3):
                    return
                continue
            awaiting_until = 0.0
            with stream:
                self._emit("status", "paused" if self.paused else "listening")
                while not self._stop.is_set() and not self._reload.is_set():
                    try:
                        data = self._audio.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    if (self.paused and not self._capture_cb) or self.speaker.speaking.is_set():
                        if awaiting_until:  # o tempo para falar o pedido só conta depois da resposta
                            awaiting_until = time.time() + AWAIT_SECONDS
                        self._emit("level", 0.0)
                        rec.Reset()
                        continue
                    samples = np.frombuffer(data, dtype=np.int16)
                    self._emit("level", min(1.0, float(np.abs(samples).mean()) / 3000.0))
                    if awaiting_until and time.time() > awaiting_until:
                        awaiting_until = 0.0
                        self._emit("status", "listening")
                    if rec.AcceptWaveform(data):
                        text = json.loads(rec.Result()).get("text", "").replace("[unk]", "").strip()
                        if not text:
                            continue
                        self._emit("heard", text)
                        if self._capture_cb:
                            cb, self._capture_cb = self._capture_cb, None
                            cb(text)
                            self._reload.set()
                            continue
                        found, rest = matcher.split_wake(text, wake_words)
                        if found and rest:
                            awaiting_until = 0.0
                            self._emit("command", rest)
                            self._emit("status", "listening")
                        elif found:
                            awaiting_until = time.time() + AWAIT_SECONDS
                            self._emit("status", "awaiting")
                        elif awaiting_until:
                            awaiting_until = 0.0
                            self._emit("command", text)
                            self._emit("status", "listening")
                    else:
                        p = json.loads(rec.PartialResult()).get("partial", "").replace("[unk]", "").strip()
                        if p:
                            self._emit("partial", p)
