"""
HC3 (Human ChatGPT Comparison Corpus) -> samples.

Englisch, gepaarte Mensch-/ChatGPT-Antworten auf dieselben Fragen
(ideal: das Modell lernt Stil, nicht Thema).

  human_answers  -> label='human', lang='en'
  chatgpt_answers-> label='ai',    lang='en'

Lädt die Rohdatei all.jsonl direkt (datasets 5.x unterstützt das
Lade-Skript HC3.py nicht mehr).
"""
import json
import os

from huggingface_hub import hf_hub_download

from chunking import chunk_text
from db import SampleWriter

CAP = int(os.getenv("HC3_CAP", "40000"))  # max. Passagen pro (label,lang)


def main():
    print("Lade HC3 (Hello-SimpleAI/HC3, all.jsonl)...")
    path = hf_hub_download("Hello-SimpleAI/HC3", "all.jsonl", repo_type="dataset")

    with SampleWriter("hc3", cap_per_cell=CAP) as w, open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if w.cell_full("human", "en") and w.cell_full("ai", "en"):
                break
            row = json.loads(line)
            for ans in row.get("human_answers") or []:
                for c in chunk_text(ans):
                    w.add("human", "en", c)
            for ans in row.get("chatgpt_answers") or []:
                for c in chunk_text(ans):
                    w.add("ai", "en", c)


if __name__ == "__main__":
    main()
