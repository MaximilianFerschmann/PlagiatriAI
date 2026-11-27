# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PlagiatriAI is a web-based AI text detection tool (German: "Plagiats- und Text-Authentizitäts-Checker"). It classifies text as human-written or AI-generated using a combination of hashed n-gram ML classification (`HashingVectorizer`, no IDF weighting) and burstiness analysis. The project is bilingual (German/English) — both the UI and the training data.

## Architecture

**Three-tier Docker Compose stack** (`docker-compose.yml`):
- **MySQL 8.0** — stores training data in the `samples` table (schema in `Database_setUp/Create_samples.sql`)
- **Python Backend** (FastAPI/uvicorn on port 8000) — serves the ML model, exposed only internally
- **Nginx Frontend** (port 80) — serves static HTML/JS/CSS and reverse-proxies `/api/` to the backend

### Backend (`backend/`)
- `main.py` — FastAPI app with two analysis endpoints: `POST /api/getAnalyse` (JSON text) and `POST /api/uploadFile` (.txt/.docx). Combines ML model probability with burstiness score (sentence length variation) to produce an AI/human percentage. Splits long inputs into ~220-word passages to match training distribution.
- `model.py` — Incremental training pipeline using `SGDClassifier` + `HashingVectorizer` (unigram+bigram, 2^18 features). Trains via `partial_fit` in chunks from MySQL. 15% hold-out test split by `id % 100`. Trains **one model per language** (`de`, `en`). Run directly (`python model.py`) to retrain and save `model_de.pkl` / `model_en.pkl`.
- `model_de.pkl`, `model_en.pkl` — serialized vectorizer + classifier per language, loaded at startup via `load_models()` (path configurable with `MODEL_DIR`).

### Frontend (`frontend/`)
- Vanilla HTML/CSS/JS (no framework, no build step). `API_Client.js` exports `getAnalyse()` and `getAnalyseFile()` using the Fetch API through the nginx proxy.

### Data Pipeline (`Database_setUp/`)
- `db.py` — shared MySQL connection and `SampleWriter` batch-insert helper with per-class caps.
- `chunking.py` — splits long texts into 30–220 word passages for training.
- Loader scripts populate the `samples` table from various sources:
  - `load_hc3.py` — HC3 dataset (English human/AI)
  - `load_cheat.py` — CHEAT dataset (English AI)
  - `load_m4_de.py` — M4 dataset (German AI)
  - `load_pan_source.py` — PAN-PC-11 corpus (English human)
  - `load_wikipedia_de.py` — German Wikipedia (German human)
  - `generate_de_ai.py` — generates German AI text via Claude API (requires `ANTHROPIC_API_KEY`)
  - `load_generated_file.py` — loads pre-generated text files

## Common Commands

```bash
# Start the full stack (MySQL + Backend + Frontend)
docker compose up --build

# Retrain the model (requires running MySQL with data)
docker compose exec backend python model.py

# Run a single data loader (from host, connects to MySQL on localhost:3306)
cd Database_setUp && pip install -r requirements.txt
python load_hc3.py

# Generate German AI training data (needs ANTHROPIC_API_KEY)
ANTHROPIC_API_KEY=... python generate_de_ai.py

# Check current data distribution in MySQL
python db.py

# Run backend locally (outside Docker)
cd backend && pip install -r requirements.txt
DB_URL="mysql+pymysql://root:MyPass123!@127.0.0.1/plagiatriai" python main.py
```

## Key Environment Variables

- `DB_URL` — SQLAlchemy connection string for backend (default: `mysql+pymysql://root:MyPass123!@mysql/plagiatriai`, uses Docker service name)
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` — individual MySQL params for `Database_setUp/` scripts (default: localhost:3306)
- `MODEL_DIR` — directory containing `model_de.pkl` and `model_en.pkl` (default: `backend/`)
- `ANTHROPIC_API_KEY` — required for `generate_de_ai.py`
- `GEN_MODEL` — Claude model for generation (default: `claude-haiku-4-5`)
- `GEN_DE_TARGET` — target passage count for German AI generation (default: 3000)

## Language

The codebase uses German for UI text, comments, variable descriptions, and log messages. Backend API field descriptions and error messages are in German. Keep this convention when making changes.
