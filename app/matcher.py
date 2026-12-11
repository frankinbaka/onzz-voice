"""Encontra o comando que mais combina com a frase falada."""
import difflib
import re
import unicodedata

FILLERS = {"o", "a", "os", "as", "um", "uma", "por", "favor", "pra", "para", "me", "no", "na",
           "nos", "nas", "de", "do", "da", "dos", "das", "ai", "e", "ae", "pfv", "ok"}


def normalize(text):
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", text).split()


def _content(tokens):
    return [t for t in tokens if t not in FILLERS] or tokens


def _tok_match(a, b):
    return a == b or (len(a) > 3 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8)


def score(phrase, text_tokens):
    ptoks = _content(normalize(phrase))
    if not ptoks:
        return 0.0
    hits = sum(1 for p in ptoks if any(_tok_match(p, t) for t in text_tokens))
    ratio = hits / len(ptoks)
    # frases mais longas que batem por completo ganham, para "afterburner e temperatura"
    # vencer "temperatura" sozinho
    return ratio + 0.08 * hits if ratio >= 0.99 else ratio * 0.9


def find_command(text, commands, threshold=0.75):
    tokens = _content(normalize(text))
    best, best_score = None, 0.0
    for cmd in commands:
        if not cmd.get("enabled", True):
            continue
        for ph in cmd.get("phrases", []):
            s = score(ph, tokens)
            if s > best_score:
                best, best_score = cmd, s
    return (best, best_score) if best_score >= threshold else (None, best_score)


def split_wake(text, wake_words):
    """Se a frase contém a palavra de ativação, devolve (True, resto da frase)."""
    tokens = normalize(text)
    for w in sorted(wake_words, key=lambda w: -len(normalize(w))):
        wt = normalize(w)
        if not wt:
            continue
        n = len(wt)
        for i in range(len(tokens) - n + 1):
            if tokens[i:i + n] == wt:
                return True, " ".join(tokens[i + n:])
    return False, ""


def _raw_words(text):
    return re.sub(r"[^\w ]+", " ", text.lower()).split()


def vocabulary(cfg):
    """Palavras para o modo preciso (com acento, como o modelo de voz conhece)."""
    words = set()
    for w in [cfg["wake_word"], *cfg.get("wake_aliases", [])]:
        words.update(_raw_words(w))
    for cmd in cfg["commands"]:
        for ph in cmd.get("phrases", []):
            words.update(_raw_words(ph))
    words.update(FILLERS)
    return sorted(words)
