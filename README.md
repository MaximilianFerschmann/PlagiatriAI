# PlagiatriAI

> Webbasiertes Tool zur Erkennung KI-generierter Texte – zweisprachig (Deutsch / Englisch).

PlagiatriAI schätzt, ob ein Text von einem Menschen oder einer KI geschrieben wurde. Dazu kombiniert es ein sprachspezifisches Machine-Learning-Modell mit einer **Burstiness-Analyse** (Variation der Satzlängen) und markiert verdächtige Sätze in einer **Heatmap**.

---

## Inhalt

1. [Features](#features)
2. [Architektur](#architektur)
3. [Projektstruktur](#projektstruktur)
4. [Schnellstart](#schnellstart)
5. [Trainingsdaten & Modelltraining](#trainingsdaten--modelltraining)
6. [API](#api)
7. [Funktionsweise der Analyse](#funktionsweise-der-analyse)
8. [Konfiguration](#konfiguration)
9. [Modell-Performance](#modell-performance)
10. [Team](#team)

---

## Features

- Analyse von **eingefügtem Text** oder **hochgeladenen Dateien** (`.txt`, `.docx`, max. 5 MB)
- **Separate Modelle** für Deutsch und Englisch, Sprache wählbar oder **automatisch erkannt**
- Ergebnis als **KI- und Mensch-Wahrscheinlichkeit** in Prozent
- **Heatmap**: Sätze, die das Modell als KI-verdächtig einstuft, werden je nach Konfidenz rot hinterlegt
- Vollständig per **Docker Compose** lauffähig, kein Build-Step im Frontend

---

## Architektur

Der Stack besteht aus drei Containern in einem gemeinsamen Docker-Netzwerk:

| Service      | Technologie          | Port              | Aufgabe                                           |
|--------------|----------------------|-------------------|---------------------------------------------------|
| **frontend** | Nginx (alpine)       | `80` (extern)     | Liefert HTML/CSS/JS aus, leitet `/api/` weiter    |
| **backend**  | FastAPI / Uvicorn    | `8000` (intern)   | Lädt die Modelle, führt die Analyse durch         |
| **mysql**    | MySQL 8.0            | `3306`            | Speichert die Trainingsdaten (Tabelle `samples`)  |

```
Browser ──► Nginx (:80) ──┬── /         → statische Dateien (frontend/)
                          └── /api/     → FastAPI (:8000) ──► model_de.pkl / model_en.pkl
                                                   │
                                   model.py ◄──────┴──► MySQL (samples)
```

---

## Projektstruktur

```
PlagiatriAI/
├── docker-compose.yml        # MySQL + Backend + Frontend
├── nginx.conf                # Static Hosting + Reverse Proxy für /api/
├── backend/
│   ├── main.py               # FastAPI-App (Endpoints, Analyse, Heatmap)
│   ├── model.py              # Trainingspipeline (DE + EN separat)
│   ├── model_de.pkl          # trainiertes deutsches Modell
│   ├── model_en.pkl          # trainiertes englisches Modell
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── index.html            # Oberfläche (Vanilla HTML)
│   ├── main.js               # UI-Logik (Tabs, Sprachwahl, Upload, Ergebnis)
│   ├── API_Client.js         # Fetch-Wrapper für die Backend-API
│   └── style.css
├── Database_setUp/
│   ├── Create_samples.sql    # Schema der Tabelle `samples`
│   ├── db.py                 # DB-Verbindung, SampleWriter, Datenverteilung
│   ├── chunking.py           # Zerlegt Texte in Passagen (30–220 Wörter)
│   ├── load_*.py             # Loader für die einzelnen Datensätze
│   ├── generate_de_ai.py     # Erzeugt deutsche KI-Texte über die Claude API
│   ├── init.sh               # Führt alle Loader nacheinander aus
│   └── Dockerfile            # Optionaler Init-Container
└── Documentation/            # Monatsberichte, GanttProject-Plan, Screenshots
```

---

## Schnellstart

**Voraussetzung:** Docker inkl. Docker Compose.

```bash
# 1. Stack bauen und starten
docker compose up --build

# 2. App im Browser öffnen
open http://localhost
```

Die trainierten Modelle (`backend/model_de.pkl`, `backend/model_en.pkl`) liegen im Repository und werden beim Start des Backends geladen – die App ist also sofort nutzbar. Eine befüllte Datenbank wird nur zum **Neu-Trainieren** benötigt.

Status prüfen:

```bash
curl http://localhost/api/health
# {"status":"healthy","models_loaded":["de","en"],"api_version":"1.0.0"}
```

### Backend lokal ohne Docker

```bash
cd backend
pip install -r requirements.txt
DB_URL="mysql+pymysql://root:MyPass123!@127.0.0.1/plagiatriai" python main.py
```

---

## Trainingsdaten & Modelltraining

### Datensätze

Alle Loader schreiben in die Tabelle `samples` (`label`, `lang`, `dataset`, `content`). Lange Texte werden mit `chunking.py` in Passagen von 30–220 Wörtern zerlegt.

| Skript                   | Datensatz            | Sprache | Label        | Standard-Limit       |
|--------------------------|----------------------|---------|--------------|----------------------|
| `load_hc3.py`            | HC3                  | EN      | human + ai   | 40 000 (`HC3_CAP`)   |
| `load_cheat.py`          | CHEAT                | EN      | ai           | 20 000 (`CHEAT_CAP`) |
| `load_pan_source.py`     | PAN-PC-11            | EN      | human        | 3 000 (`PAN_CAP`)    |
| `load_m4_de.py`          | M4                   | DE      | ai           | 10 000 (`M4_CAP`)    |
| `load_wikipedia_de.py`   | Wikipedia (DE)       | DE      | human        | 8 000 (`WIKI_DE_CAP`)|
| `generate_de_ai.py`      | Claude API           | DE      | ai           | 3 000 (`GEN_DE_TARGET`) |
| `load_generated_file.py` | `generated_de.txt`   | DE      | ai           | –                    |

> Der PAN-PC-11-Korpus muss lokal vorliegen (`PAN_DATA_DIR`), alle anderen Datensätze werden automatisch heruntergeladen.

### Datenbank befüllen

**Variante A – vom Host** (MySQL läuft auf `localhost:3306`):

```bash
cd Database_setUp
pip install -r requirements.txt
mysql -h127.0.0.1 -uroot -p plagiatriai < Create_samples.sql

python load_hc3.py
python load_wikipedia_de.py
# … weitere Loader nach Bedarf

# Optional: deutsche KI-Texte generieren
ANTHROPIC_API_KEY=... python generate_de_ai.py

# Datenverteilung prüfen
python db.py
```

**Variante B – Init-Container:** Den auskommentierten Service `init` in `docker-compose.yml` aktivieren. `init.sh` wartet auf MySQL, legt die Tabelle an, führt alle Loader aus und überspringt PAN bzw. die Claude-Generierung, wenn Korpus bzw. API-Key fehlen.

### Modelle trainieren

```bash
docker compose exec backend python model.py
```

Das Training läuft pro Sprache:

- `HashingVectorizer` (Uni- + Bigramme, 2¹⁸ Features, L2-Norm)
- `SGDClassifier` (Log-Loss) mit **inkrementellem Training** (`partial_fit`) in Chunks à 2 000 Zeilen direkt aus MySQL
- Klassengewichte gleichen das Verhältnis Mensch/KI aus
- **15 % Hold-out-Testset** über `id % 100 < 15`
- Ausgabe von Accuracy, ROC-AUC, Confusion-Matrix und Classification Report
- Speichern als `model_de.pkl` / `model_en.pkl`

---

## API

Alle Endpoints sind über Nginx unter `http://localhost/api/` erreichbar.

| Methode | Pfad               | Beschreibung                                  |
|---------|--------------------|-----------------------------------------------|
| `POST`  | `/api/getAnalyse`  | Analysiert Text (JSON)                        |
| `POST`  | `/api/uploadFile`  | Analysiert eine Datei (`.txt` / `.docx`)      |
| `GET`   | `/api/health`      | Status und geladene Modelle                   |
| `GET`   | `/api/`            | API-Info                                      |

### Text analysieren

```bash
curl -X POST http://localhost/api/getAnalyse \
  -H "Content-Type: application/json" \
  -d '{"text": "Hier steht der zu prüfende Text …", "lang": "auto"}'
```

`lang`: `de`, `en` oder `auto` (Standard).

### Datei analysieren

```bash
curl -X POST "http://localhost/api/uploadFile?lang=auto" \
  -F "file=@aufsatz.docx"
```

### Antwort

```json
{
  "ai_score": 73.4,
  "human_score": 26.6,
  "burstiness": 0.2841,
  "heatmap_text": "… <span class=\"hi\" …>verdächtiger Satz</span> …",
  "detected_lang": "de"
}
```

---

## Funktionsweise der Analyse

1. **Spracherkennung** (bei `lang=auto`): Anteil häufiger deutscher Funktionswörter > 8 % → Deutsch, sonst Englisch.
2. **Passagen-Splitting**: Lange Texte werden in ~220-Wort-Passagen zerlegt, damit die Eingabe der Trainingsverteilung entspricht. Die KI-Wahrscheinlichkeit ist der Mittelwert über alle Passagen.
3. **Burstiness**: Variationskoeffizient der Satzlängen (Standardabweichung / Mittelwert). Menschliche Texte schwanken stärker, KI-Texte sind gleichförmiger.
4. **Gesamtwert**:
   ```
   KI-Score = 0.9 × Modellwahrscheinlichkeit + 0.1 × (1 − min(1, Burstiness))
   ```
   Fehlt das Modell einer Sprache, wird ausschließlich die Burstiness verwendet.
5. **Heatmap**: Jeder Satz mit mindestens 4 Wörtern wird einzeln klassifiziert. Ab einer KI-Wahrscheinlichkeit von 50 % wird er markiert – je höher die Konfidenz, desto kräftiger das Rot.

---

## Konfiguration

| Variable              | Verwendet in       | Beschreibung                                  | Standard                                              |
|-----------------------|--------------------|-----------------------------------------------|-------------------------------------------------------|
| `DB_URL`              | Backend            | SQLAlchemy-Connection-String                  | `mysql+pymysql://root:MyPass123!@mysql/plagiatriai`   |
| `MODEL_DIR`           | Backend            | Verzeichnis der `.pkl`-Modelle                | `backend/`                                            |
| `DB_HOST`, `DB_PORT`  | Database_setUp     | MySQL-Host und -Port                          | `127.0.0.1`, `3306`                                   |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Database_setUp | Zugangsdaten und Datenbank         | `root`, `MyPass123!`, `plagiatriai`                   |
| `ANTHROPIC_API_KEY`   | `generate_de_ai.py`| API-Key für die Textgenerierung               | –                                                     |
| `GEN_MODEL`           | `generate_de_ai.py`| Claude-Modell                                 | `claude-haiku-4-5`                                    |
| `GEN_DE_TARGET`       | `generate_de_ai.py`| Anzahl zu erzeugender Passagen                | `3000`                                                |
| `*_CAP`               | Loader             | Max. Passagen pro Datensatz (siehe oben)      | je nach Loader                                        |
| `PAN_DATA_DIR`        | `load_pan_source.py`| Pfad zum PAN-PC-11-Korpus                    | –                                                     |
| `GEN_FILE`            | `load_generated_file.py` | Pfad zur Datei mit generierten Texten   | `Database_setUp/generated_de.txt`                     |

> ⚠️ Die Zugangsdaten in `docker-compose.yml` sind Entwicklungs-Defaults. Für einen produktiven Einsatz Passwörter ändern, Port `3306` nicht nach außen freigeben und CORS in `backend/main.py` einschränken.

---

## Modell-Performance

Gemessen auf dem 15-%-Hold-out-Testset (Stand: Juni 2026):

| Modell       | Accuracy | ROC-AUC | Trainingsdaten     |
|--------------|----------|---------|--------------------|
| **Deutsch**  | 90,1 %   | 0,964   | ~17 600 Passagen   |
| **Englisch** | 89,5 %   | 0,959   | ~119 600 Passagen  |

> Die Ergebnisse sind Wahrscheinlichkeiten, keine Beweise. Kurze Texte (wenige Sätze) liefern deutlich unzuverlässigere Werte.

---

## Team

Schulprojekt von

- **Maximilian Ferschmann** – Projektleitung, ML-Modell, Backend, Daten-Pipeline
- **Daniel Schachner**
- **Benjamin Huskic-Santic** – Frontend / UI

Monatsberichte und Projektplan befinden sich im Ordner [`Documentation/`](Documentation/).
