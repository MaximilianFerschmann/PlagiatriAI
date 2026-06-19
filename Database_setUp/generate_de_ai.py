"""
Generiert deutsche KI-Texte mit Claude -> samples (label='ai', lang='de').

Zweck: die deutsche KI-Seite auffüllen (Engpass), mit möglichst viel
Vielfalt (Themen × Stile × Längen × Temperatur), damit das Modell nicht
einen einzigen Stil auswendig lernt.

Voraussetzung: ANTHROPIC_API_KEY in der Umgebung.
"""
import os
import random
import time

import anthropic

from chunking import chunk_text
from db import SampleWriter

MODEL = os.getenv("GEN_MODEL", "claude-haiku-4-5")
TARGET = int(os.getenv("GEN_DE_TARGET", "3000"))   # Ziel: Anzahl Passagen
TEXTS_PER_CALL = 5                                  # Texte pro API-Aufruf (Delimiter-getrennt)
DELIM = "=====TEXT====="

TOPICS = [
    "Klimawandel", "künstliche Intelligenz", "die Geschichte Roms", "gesunde Ernährung",
    "Fußball", "klassische Musik", "Quantenphysik", "Reisen in Japan", "Gartenarbeit",
    "die Französische Revolution", "Programmieren lernen", "Bienen und Imkerei",
    "Sterne und Astronomie", "Philosophie der Antike", "Elektroautos", "Schach",
    "die Alpen", "Kaffeezubereitung", "Yoga", "Wirtschaftspolitik", "Vulkane",
    "das menschliche Gehirn", "Mittelalterliche Burgen", "Fotografie", "Recycling",
    "Wölfe", "Brettspiele", "die Mondlandung", "Brotbacken", "digitale Privatsphäre",
    "Ozeane", "Architektur der Moderne", "Sprachenlernen", "Vögel im Winter",
    "erneuerbare Energien", "die Seidenstraße", "Schlaf und Gesundheit", "Höhlen",
]
STYLES = [
    "ein sachlicher Lexikonartikel", "ein persönlicher Blogbeitrag",
    "ein Zeitungsbericht", "eine Schritt-für-Schritt-Erklärung",
    "ein Meinungsessay", "eine Produktbeschreibung", "eine kurze Geschichte",
    "ein Ratgebertext", "eine E-Mail an einen Freund", "eine Schulaufsatz-Antwort",
]


def build_prompt():
    topic = random.choice(TOPICS)
    style = random.choice(STYLES)
    words = random.choice([120, 160, 200, 240])

    # DEBUG-LOG: Zeigt die gewählte Kombination im Terminal an
    print(f"[DEBUG] Generiere Prompt mit Thema: '{topic}', Stil: '{style}', Wortanzahl: ~{words}")

    return (
        f"Schreibe {TEXTS_PER_CALL} voneinander unabhängige deutsche Texte. "
        f"Jeder Text ist {style} zum Thema „{topic}“ oder einem verwandten Thema, "
        f"jeweils ca. {words} Wörter. Variiere Inhalt und Formulierungen zwischen den Texten. "
        f"Gib NUR die Texte aus, getrennt durch eine Zeile mit genau „{DELIM}“. "
        f"Keine Überschriften, keine Nummerierung, keine Vorbemerkungen."
    )


def main():
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("✗ ANTHROPIC_API_KEY nicht gesetzt — Generierung übersprungen.")
        print("  Setze den Key und führe dieses Skript erneut aus, um die")
        print("  deutsche KI-Seite aufzufüllen.")
        return

    client = anthropic.Anthropic()
    print(f"Generiere deutsche KI-Texte mit {MODEL} (Ziel {TARGET} Passagen)...")

    with SampleWriter("generated", cap_per_cell=TARGET) as w:
        while not w.cell_full("ai", "de"):
            print("\n--- Starte Generierung eines neuen Chunks ---")
            try:
                print(f"[DEBUG] Sende Anfrage an API (Modell: {MODEL})...")
                resp = client.messages.create(
                    model=MODEL,
                    max_tokens=4000,
                    temperature=1.0,
                    messages=[{"role": "user", "content": build_prompt()}],
                )
                print(f"[DEBUG] API-Antwort erhalten.")
            except anthropic.RateLimitError:
                print("  Rate limit — warte 20s...")
                time.sleep(20)
                continue
            except anthropic.APIError as e:
                print(f"  API-Fehler: {e} — warte 10s...")
                time.sleep(10)
                continue

            text = "".join(b.text for b in resp.content if b.type == "text")

            # Text aufteilen anhand des Delimiters
            parts = text.split(DELIM)
            print(f"[DEBUG] Rohtext erhalten. Länge: {len(text)} Zeichen. Gefundene Teile durch Delimiter: {len(parts)}")

            added_chunks_in_loop = 0
            for i, part in enumerate(parts, 1):
                clean_part = part.strip()
                chunks = chunk_text(clean_part)
                print(f"[DEBUG] Teil {i} in {len(chunks)} Chunks aufgeteilt.")

                for c in chunks:
                    w.add("ai", "de", c)
                    added_chunks_in_loop += 1

            print(f"[DEBUG] In diesem Durchlauf hinzugefügte Passagen: {added_chunks_in_loop}")
            print(f"  Fortschritt: {w.counts.get(('ai','de'), 0)}/{TARGET}")

    print("\n✓ Generierung abgeschlossen!")


if __name__ == "__main__":
    main()