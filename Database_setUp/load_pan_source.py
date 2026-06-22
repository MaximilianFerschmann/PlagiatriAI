"""
PAN-PC-11 source-Dokumente -> samples (ergänzende englische Menschentexte).

Nur `source`-Dokumente (echte Menschentexte), gechunkt und stark gedeckelt,
um Vielfalt zu erhöhen, ohne dass "alte Literatur" das Mensch-Signal dominiert.
Pro Dokument nur wenige Passagen, dafür über viele Dokumente verteilt.
"""
import os
from pathlib import Path

from chunking import chunk_text
from db import SampleWriter

CAP = int(os.getenv("PAN_CAP", "3000"))                 # Gesamt-Passagen
MAX_CHUNKS_PER_DOC = int(os.getenv("PAN_PER_DOC", "3"))  # Diversität statt Masse

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(os.getenv("PAN_DATA_DIR", str(ROOT)))
CORPORA = [
    DATA_DIR / "pan-plagiarism-corpus-2011",
    DATA_DIR / "pan-plagiarism-corpus-2011_part2",
]


def iter_source_files():
    for corpus in CORPORA:
        for i in range(1, 24):
            part = corpus / "external-detection-corpus" / "source-document" / f"part{i}"
            if not part.is_dir():
                continue
            for path in sorted(part.glob("*.txt")):
                yield path


def main():
    print(f"Lade PAN source-Dokumente (Cap {CAP}, {MAX_CHUNKS_PER_DOC}/Doc)...")
    found_any = False
    with SampleWriter("pan_source", cap_per_cell=CAP) as w:
        for path in iter_source_files():
            found_any = True
            if w.cell_full("human", "en"):
                break
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            added = 0
            for c in chunk_text(text):
                if added >= MAX_CHUNKS_PER_DOC:
                    break
                if w.add("human", "en", c):
                    added += 1

    if not found_any:
        print(f"  ! Keine PAN-Korpus-Verzeichnisse unter {ROOT} gefunden.")


if __name__ == "__main__":
    main()
