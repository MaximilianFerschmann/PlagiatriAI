"""
Gemeinsame Text-Chunking-Logik für alle Daten-Loader.

Ziel: lange Texte (z. B. PAN-Bücher mit ~200k Zeichen) in absatzgroße
Passagen zerlegen, damit das Training zur Inferenz passt (Nutzer fügen
kurze Texte ein, keine ganzen Bücher).
"""
import re

MIN_WORDS = 30    # kürzere Passagen verwerfen (zu wenig Signal)
MAX_WORDS = 220   # längere Passagen in Fenster zerlegen
HARD_FLOOR = 18   # absolute Untergrenze, falls ein Text sonst ganz wegfiele

_WS = re.compile(r"\s+")
_PARA = re.compile(r"\n\s*\n")
_SENT = re.compile(r"(?<=[.!?])\s+")


def _norm(text: str) -> str:
    return _WS.sub(" ", text).strip()


def _split_long(words, max_words=MAX_WORDS):
    """Eine zu lange Wortliste in aufeinanderfolgende Fenster zerlegen."""
    for i in range(0, len(words), max_words):
        yield words[i:i + max_words]


def chunk_text(text, min_words=MIN_WORDS, max_words=MAX_WORDS):
    """
    Zerlegt `text` in eine Liste absatzgroßer Passagen.

    - Splittet zuerst an Leerzeilen (Absätze), dann an Satzgrenzen.
    - Passagen werden bis ~max_words aufgefüllt.
    - Passagen < min_words werden verworfen.
    - Fällt dadurch alles weg, wird der ganze (normalisierte) Text als
      eine Passage zurückgegeben, sofern er >= HARD_FLOOR Wörter hat.
    """
    if not text or not text.strip():
        return []

    chunks = []
    for para in _PARA.split(text):
        para = _norm(para)
        if not para:
            continue

        sentences = _SENT.split(para)
        buf = []
        buf_len = 0
        for sent in sentences:
            w = sent.split()
            if not w:
                continue
            # Sehr langer Einzelsatz -> hart in Fenster zerlegen
            if len(w) > max_words:
                if buf:
                    chunks.append(" ".join(buf))
                    buf, buf_len = [], 0
                for window in _split_long(w, max_words):
                    chunks.append(" ".join(window))
                continue
            if buf_len + len(w) > max_words and buf:
                chunks.append(" ".join(buf))
                buf, buf_len = [], 0
            buf.extend(w)
            buf_len += len(w)
        if buf:
            chunks.append(" ".join(buf))

    good = [c for c in chunks if len(c.split()) >= min_words]
    if good:
        return good

    whole = _norm(text)
    return [whole] if len(whole.split()) >= HARD_FLOOR else []
