"""
Lädt selbst geschriebene deutsche KI-Texte aus einer Datei -> samples.

Datei: generated_de.txt, Texte getrennt durch eine Zeile mit genau '====='.
  -> label='ai', lang='de', dataset='generated'

So lässt sich die deutsche KI-Seite ohne API-Key auffüllen (Texte werden
direkt in dieser Claude-Code-Session erzeugt und hier eingespielt).
"""
import os
from chunking import chunk_text
from db import SampleWriter

FILE = os.getenv("GEN_FILE", os.path.join(os.path.dirname(__file__), "generated_de.txt"))
DELIM = "====="


def main():
    if not os.path.exists(FILE):
        print(f"✗ Datei nicht gefunden: {FILE}")
        return
    with open(FILE, encoding="utf-8") as f:
        raw = f.read()

    texts = [t.strip() for t in raw.split(DELIM)]
    texts = [t for t in texts if t]
    print(f"{len(texts)} Texte in {os.path.basename(FILE)} gefunden.")

    with SampleWriter("generated") as w:
        for t in texts:
            for c in chunk_text(t):
                w.add("ai", "de", c)


if __name__ == "__main__":
    main()
