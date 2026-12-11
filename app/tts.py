"""Voz das respostas: IA (Microsoft neural via edge-tts) ou voz do Windows (SAPI)."""
import asyncio
import ctypes
import os
import queue
import tempfile
import threading


def _play_mp3(path):
    mci = ctypes.windll.winmm.mciSendStringW
    mci(f'open "{path}" type mpegvideo alias onzzvoz', None, 0, 0)
    mci("play onzzvoz wait", None, 0, 0)
    mci("close onzzvoz", None, 0, 0)


def _speak_edge(text, voice):
    import edge_tts
    import hashlib
    # frases repetidas (como a saudação) ficam guardadas e tocam na hora
    cache = os.path.join(tempfile.gettempdir(), "onzzvoice_tts")
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, hashlib.md5(f"{voice}|{text}".encode()).hexdigest() + ".mp3")
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        asyncio.run(edge_tts.Communicate(text, voice).save(path))
    _play_mp3(path)


class Speaker:
    def __init__(self):
        self._q = queue.Queue()
        self.voice_name = ""
        self.speaking = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    @staticmethod
    def list_voices():
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            v = win32com.client.Dispatch("SAPI.SpVoice")
            return [v.GetVoices().Item(i).GetDescription() for i in range(v.GetVoices().Count)]
        except Exception:
            return []

    def say(self, text):
        if text:
            self._q.put(text)

    def _pick_voice(self, sp):
        voices = sp.GetVoices()
        wanted = self.voice_name.lower().removeprefix("sapi:")
        fallback = None
        for i in range(voices.Count):
            desc = voices.Item(i).GetDescription().lower()
            if wanted and wanted == desc:
                return voices.Item(i)
            if fallback is None and ("portug" in desc or "brazil" in desc or "maria" in desc or "daniel" in desc):
                fallback = voices.Item(i)
        return fallback

    def _run(self):
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            sp = win32com.client.Dispatch("SAPI.SpVoice")
        except Exception:
            return
        current = None
        while True:
            text = self._q.get()
            try:
                if self.voice_name.startswith("edge:"):
                    self.speaking.set()
                    try:
                        _speak_edge(text, self.voice_name[5:])
                        continue
                    except Exception:
                        pass  # sem internet: cai para a voz do Windows
                if current != self.voice_name:
                    v = self._pick_voice(sp)
                    if v is not None:
                        sp.Voice = v
                    current = self.voice_name
                self.speaking.set()
                sp.Speak(text)
            except Exception:
                pass
            finally:
                self.speaking.clear()
