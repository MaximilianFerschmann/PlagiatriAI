"""
SemEval-2024 Task 8 (M4-Lineage), deutsche Teilmenge -> samples.

Quelle: d0rj/SemEval2024-task8, subtaskA_multilingual. Der dev-Split enthält
1000 deutsche Texte (source == 'german'), je 500 menschlich und 500 von ChatGPT
(label 0 = human, 1 = machine).

  label 0 -> label='human', lang='de'
  label 1 -> label='ai',    lang='de'

Liefert echte (nicht selbst generierte) deutsche KI-Texte als Basis;
generate_de_ai.py füllt darüber hinaus auf.
"""
import os

import pandas as pd
from huggingface_hub import hf_hub_download

from chunking import chunk_text
from db import SampleWriter

CAP = int(os.getenv("M4_CAP", "10000"))
REPO = "d0rj/SemEval2024-task8"
# Nur dev enthält Deutsch; train/test haben keine deutschen Quellen.
FILES = ["subtaskA_multilingual/dev-00000-of-00001.parquet"]


def main():
    print(f"Lade SemEval-2024 Task 8 (deutsch) aus {REPO}...")
    frames = []
    for fn in FILES:
        path = hf_hub_download(REPO, fn, repo_type="dataset")
        frames.append(pd.read_parquet(path, columns=["text", "label", "source"]))
    df = pd.concat(frames, ignore_index=True)
    df = df[df["source"].astype(str).str.lower() == "german"]
    print(f"  {len(df)} deutsche Zeilen gefunden.")

    with SampleWriter("m4", cap_per_cell=CAP) as w:
        for text, label in zip(df["text"], df["label"]):
            if not isinstance(text, str):
                continue
            target = "ai" if int(label) == 1 else "human"
            for c in chunk_text(text):
                w.add(target, "de", c)


if __name__ == "__main__":
    main()
