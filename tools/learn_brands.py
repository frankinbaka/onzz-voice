"""Mede como o reconhecimento escreve cada marca e grava app/brand_aliases.json.

Gera "abrir <marca>" com 4 vozes (Maria do Windows + 3 vozes neurais), passa pelo Vosk
e guarda o que ele escreveu. Uso: python tools/learn_brands.py <pasta do modelo vosk>
Precisa de internet (vozes neurais) e do ffmpeg no PATH.
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import edge_tts  # noqa: E402
import vosk  # noqa: E402

from app import brands  # noqa: E402

EDGE = ["pt-BR-FranciscaNeural", "pt-BR-AntonioNeural", "pt-BR-ThalitaMultilingualNeural"]
TMP = os.path.join(tempfile.gettempdir(), "onzz_learn")
os.makedirs(TMP, exist_ok=True)


def sapi_wav(text, path):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    v = win32com.client.Dispatch("SAPI.SpVoice")
    for i in range(v.GetVoices().Count):
        if "maria" in v.GetVoices().Item(i).GetDescription().lower():
            v.Voice = v.GetVoices().Item(i)
    fmt = win32com.client.Dispatch("SAPI.SpAudioFormat")
    fmt.Type = 18  # SAFT16kHz16BitMono
    st = win32com.client.Dispatch("SAPI.SpFileStream")
    st.Format = fmt
    st.Open(path, 3)
    v.AudioOutputStream = st
    v.Speak(text)
    st.Close()


async def edge_wav(text, voice, path):
    mp3 = path + ".mp3"
    for _ in range(3):
        try:
            await edge_tts.Communicate(text, voice).save(mp3)
            break
        except Exception:
            await asyncio.sleep(1)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "quiet", "-i", mp3, "-ar", "16000", "-ac", "1", path], check=True)


def transcribe(model, path):
    rec = vosk.KaldiRecognizer(model, 16000)
    with wave.open(path, "rb") as w:
        while data := w.readframes(4000):
            rec.AcceptWaveform(data)
    return json.loads(rec.FinalResult()).get("text", "")


async def main():
    vosk.SetLogLevel(-1)
    model = vosk.Model(sys.argv[1])
    jobs = []
    for i, (name, _u, _x) in enumerate(brands.BRANDS):
        text = f"abrir {name}"
        for j, voice in enumerate(EDGE):
            jobs.append((name, os.path.join(TMP, f"{i}_{j}.wav"), voice, text))
        jobs.append((name, os.path.join(TMP, f"{i}_m.wav"), None, text))
    sem = asyncio.Semaphore(8)

    async def make(job):
        name, path, voice, text = job
        async with sem:
            if voice:
                await edge_wav(text, voice, path)
            else:
                await asyncio.to_thread(sapi_wav, text, path)

    await asyncio.gather(*(make(j) for j in jobs), return_exceptions=True)

    learned, heard = {}, {}
    for name, path, voice, _t in jobs:
        if not os.path.isfile(path):
            continue
        t = transcribe(model, path)
        toks = brands.normalize(t)
        if toks and toks[0] in ("abrir", "abri", "abre", "a"):
            toks = toks[1:]
        rest = " ".join(toks)
        heard.setdefault(name, []).append(rest)
        if rest and rest != " ".join(brands.normalize(name)):
            learned.setdefault(name, [])
            if rest not in learned[name]:
                learned[name].append(rest)
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "brand_aliases.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(learned, f, ensure_ascii=False, indent=1)
    with open(os.path.join(TMP, "heard.json"), "w", encoding="utf-8") as f:
        json.dump(heard, f, ensure_ascii=False, indent=1)
    print("marcas:", len(heard), "| amostras:", sum(len(v) for v in heard.values()))


if __name__ == "__main__":
    asyncio.run(main())
