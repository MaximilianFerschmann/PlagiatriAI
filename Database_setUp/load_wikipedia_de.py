"""
Deutsche Wikipedia -> samples (garantierte deutsche Menschentexte).

Fallback/Ergänzung für die Mensch-Seite Deutsch, falls M4 nicht verfügbar ist.
Lädt streaming, chunkt Artikeltexte in Absätze.
  -> label='human', lang='de', dataset='wikipedia'
"""
import os
from datasets import load_dataset
from chunking import chunk_text
from db import SampleWriter

CAP = int(os.getenv("WIKI_DE_CAP", "8000"))
DATASET = os.getenv("WIKI_DATASET", "wikimedia/wikipedia")
CONFIG = os.getenv("WIKI_CONFIG", "20231101.de")


def main():
    print(f"Lade deutsche Wikipedia ({DATASET}/{CONFIG}, streaming, Cap {CAP})...")
    ds = load_dataset(DATASET, CONFIG, split="train", streaming=True)

    with SampleWriter("wikipedia", cap_per_cell=CAP) as w:
        for row in ds:
            text = row.get("text")
            if not isinstance(text, str):
                continue
            # Pro Artikel nur wenige Passagen -> Themenvielfalt
            added = 0
            for c in chunk_text(text):
                if added >= 2:
                    break
                if w.add("human", "de", c):
                    added += 1
            if w.cell_full("human", "de"):
                break


if __name__ == "__main__":
    main()
