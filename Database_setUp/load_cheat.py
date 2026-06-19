"""
CHEAT (ChatGPT-writtEn AbsTracts) -> samples.

Englische wissenschaftliche Abstracts (IEEE), Mensch vs. ChatGPT.
  ieee-init.jsonl                -> label='human'
  ieee-chatgpt-generation.jsonl  -> label='ai'
  ieee-chatgpt-polish.jsonl      -> label='ai'
  ieee-chatgpt-fusion.jsonl      -> label='ai'

Bezugsquelle (eine davon, automatisch versucht):
  1) Lokales Verzeichnis via Env CHEAT_DIR (enthält die .jsonl-Dateien)
  2) GitHub-Raw des offiziellen Repos botianzhe/CHEAT (Env CHEAT_BASE_URL überschreibbar)

Falls beides fehlschlägt: Dateien manuell von https://github.com/botianzhe/CHEAT
herunterladen und CHEAT_DIR setzen.
"""
import io
import json
import os
import urllib.request

from chunking import chunk_text
from db import SampleWriter

CAP = int(os.getenv("CHEAT_CAP", "20000"))  # max. Passagen pro (label,lang)
CHEAT_DIR = os.getenv("CHEAT_DIR")
BASE_URL = os.getenv(
    "CHEAT_BASE_URL",
    "https://raw.githubusercontent.com/botianzhe/CHEAT/main/data",
)

FILES = {
    "human": ["ieee-init.jsonl"],
    "ai": [
        "ieee-chatgpt-generation.jsonl",
        "ieee-chatgpt-polish.jsonl",
        "ieee-chatgpt-fusion.jsonl",
    ],
}

TEXT_KEYS = ("abstract", "content", "text", "generation", "output")


def _iter_lines(filename):
    """Liefert Zeilen aus lokaler Datei oder GitHub-Raw."""
    if CHEAT_DIR:
        path = os.path.join(CHEAT_DIR, filename)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                yield from f
            return
        print(f"  ! {path} nicht gefunden, versuche Download...")
    url = f"{BASE_URL}/{filename}"
    print(f"  -> lade {url}")
    with urllib.request.urlopen(url, timeout=60) as resp:
        data = resp.read().decode("utf-8", errors="ignore")
    yield from io.StringIO(data)


def _extract_text(obj):
    for k in TEXT_KEYS:
        v = obj.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return None


def load_file(filename, label, writer):
    n = 0
    try:
        for line in _iter_lines(filename):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = _extract_text(obj)
            if not text:
                continue
            for c in chunk_text(text):
                if writer.add(label, "en", c):
                    n += 1
            if writer.cell_full(label, "en"):
                break
    except Exception as e:
        print(f"  ! Fehler bei {filename}: {e}")
    print(f"  {filename}: {n} Passagen ({label})")


def main():
    print("Lade CHEAT...")
    with SampleWriter("cheat", cap_per_cell=CAP) as w:
        for label, files in FILES.items():
            for fn in files:
                if w.cell_full(label, "en"):
                    break
                load_file(fn, label, w)


if __name__ == "__main__":
    main()
