# PlagiatriAI

Webbasiertes Tool zur Erkennung von KI-generierten Texten. Klassifiziert Texte als menschlich oder KI-geschrieben mithilfe sprachspezifischer ML-Modelle (Deutsch + Englisch) und Burstiness-Analyse.

## Architektur

Docker-Compose-Stack aus drei Containern:

| Service | Technologie | Port |
|---------|-------------|------|
| **Datenbank** | MySQL 8.0 | 3306 (intern) |
| **Backend** | FastAPI / Uvicorn | 8000 (intern) |
| **Frontend** | Nginx + Vanilla JS | 80 (extern) |

```
Browser ──► Nginx (:80) ──► /api/ ──► FastAPI (:8000) ──► MySQL
                │                          │
                └── HTML/CSS/JS            └── main.py
```

### Backend (`backend/`)

- **`main.py`** — FastAPI-App mit zwei Endpoints: `POST /api/getAnalyse` (JSON) und `POST /api/uploadFile` (.txt/.docx). Akzeptiert einen `lang`-Parameter (`de`, `en` oder `auto`). Bei `auto` wird die Sprache automatisch erkannt. Kombiniert die ML-Modell-Wahrscheinlichkeit mit einem Burstiness-Score (Satzlängenvariation) zum Endergebnis.
- **`model.py`** — Trainingspipeline mit `SGDClassifier` + `HashingVectorizer` (Unigram + Bigram, 2^18 Features). Trainiert **separate Modelle pro Sprache** (`model_de.pkl`, `model_en.pkl`) via `partial_fit` in Chunks aus MySQL. 15% Hold-out-Test-Split nach `id % 100`.

### Frontend (`frontend/`)

Vanilla HTML/CSS/JS ohne Framework oder Build-Step. Sprachauswahl (Auto / Deutsch / English) vor der Analyse. Ergebnis zeigt KI-/Mensch-Wahrscheinlichkeit, verwendetes Modell und eine Heatmap verdaechtiger Passagen.

### Daten-Pipeline (`Database_setUp/`)

Loader-Skripte befuellen die `samples`-Tabelle aus verschiedenen Quellen:

| Skript | Datensatz | Sprache | Label |
|--------|-----------|---------|-------|
| `load_hc3.py` | HC3 | EN | human + ai |
| `load_cheat.py` | CHEAT | EN | ai |
| `load_pan_source.py` | PAN-PC-11 | EN | human |
| `load_m4_de.py` | M4 | DE | ai |
| `load_wikipedia_de.py` | Wikipedia | DE | human |
| `generate_de_ai.py` | Claude API | DE | ai |

## Schnellstart

```bash
# Stack starten (MySQL + Backend + Frontend)
docker compose up --build

# Modelle trainieren (setzt befuellte Datenbank voraus)
docker compose exec backend python model.py

# App oeffnen
open http://localhost
```

## Daten laden und trainieren

```bash
# Datenbank befuellen (vom Host, MySQL muss auf localhost:3306 laufen)
cd Database_setUp && pip install -r requirements.txt
python load_hc3.py
python load_wikipedia_de.py
# ... weitere Loader nach Bedarf

# Datenverteilung pruefen
python db.py

# Deutsche KI-Texte generieren (benoetigt API-Key)
ANTHROPIC_API_KEY=... python generate_de_ai.py

# Modelle neu trainieren
docker compose exec backend python model.py
```

## Umgebungsvariablen

| Variable | Beschreibung | Default |
|----------|-------------|---------|
| `DB_URL` | SQLAlchemy-Connection-String (Backend) | `mysql+pymysql://root:MyPass123!@mysql/plagiatriai` |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | MySQL-Parameter fuer `Database_setUp/`-Skripte | `localhost:3306` |
| `MODEL_DIR` | Verzeichnis fuer `model_de.pkl` und `model_en.pkl` | `backend/` |
| `ANTHROPIC_API_KEY` | Fuer `generate_de_ai.py` | - |
| `GEN_MODEL` | Claude-Modell fuer Textgenerierung | `claude-haiku-4-5` |
| `GEN_DE_TARGET` | Zielanzahl deutscher KI-Passagen | `3000` |

## Modell-Performance

Separate Modelle pro Sprache (Stand: Juni 2025):

| Modell | Accuracy | ROC-AUC | Trainingsdaten |
|--------|----------|---------|----------------|
| **Deutsch** | 90.1% | 0.964 | ~17.600 Passagen |
| **Englisch** | 89.5% | 0.959 | ~119.600 Passagen |

## Team

Huskic-Santic, Ferschmann, Schachner
