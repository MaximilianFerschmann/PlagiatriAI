from fastapi import FastAPI, HTTPException, UploadFile, File
from starlette.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import os
import io
import sys
import statistics
import re
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

# Add current directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from model import load_models, get_engine

# ════════════════════════════════════════════════════════════════
# CONSTANTS
# ════════════════════════════════════════════════════════════════
SIMILARITY_THRESHOLD = 0.05
LONG_SENTENCE_THRESHOLD = 15
SHORT_SENTENCE_THRESHOLD = 5
MODEL_WEIGHT = 0.9
BURSTINESS_WEIGHT = 0.1
MIN_SENTENCES_FOR_BURSTINESS = 3

# ════════════════════════════════════════════════════════════════
# FASTAPI SETUP
# ════════════════════════════════════════════════════════════════
app = FastAPI(
    title="Text Analysis API",
    description="Detect AI-generated content",
    version="1.0.0"
)

# Restrictive CORS (ändern für Production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


# ════════════════════════════════════════════════════════════════
# LANGUAGE DETECTION
# ════════════════════════════════════════════════════════════════
_DE_WORDS = frozenset([
    "der", "die", "das", "und", "ist", "ein", "eine", "nicht", "sich", "mit",
    "auf", "für", "von", "werden", "den", "dem", "des", "auch", "nach", "wie",
    "aber", "noch", "kann", "sind", "wird", "hat", "haben", "oder", "dass",
    "es", "ich", "wir", "sie", "er", "zum", "zur", "bei", "über", "aus",
    "wenn", "diese", "dieser", "dieses", "einem", "einer", "durch", "können",
    "sehr", "hier", "mehr", "dann", "nur", "schon", "vor", "zwischen",
])


def detect_language(text: str) -> str:
    words = re.findall(r'\b[a-zäöüß]+\b', text.lower())
    if not words:
        return "en"
    de_count = sum(1 for w in words if w in _DE_WORDS)
    ratio = de_count / len(words)
    return "de" if ratio > 0.08 else "en"


# ════════════════════════════════════════════════════════════════
# DATA MODELS
# ════════════════════════════════════════════════════════════════
class AnalyseRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text zum Analysieren")
    lang: str = Field("auto", description="Sprache: 'de', 'en' oder 'auto'")


class SimilarityMatch(BaseModel):
    name: str
    score: float


class AnalysisResponse(BaseModel):
    ai_score: float = Field(..., ge=0, le=100, description="KI-Wahrscheinlichkeit in %")
    human_score: float = Field(..., ge=0, le=100, description="Mensch-Wahrscheinlichkeit in %")
    heatmap_text: str
    burstiness: float = Field(..., description="Debug: Burstiness-Score")
    detected_lang: str = Field(..., description="Erkannte oder gewählte Sprache (de/en)")


# ════════════════════════════════════════════════════════════════
# GLOBAL STATE
# ════════════════════════════════════════════════════════════════
models = {}
engine = get_engine()


def init_model():
    """Initialisiere sprachspezifische Modelle beim Startup."""
    global models
    try:
        models = load_models()
        if models:
            logger.info(f"✓ Modelle geladen: {list(models.keys())}")
        else:
            logger.warning("⚠ Keine Modelldateien gefunden")
    except Exception as e:
        logger.error(f"✗ Fehler beim Laden der Modelle: {e}")
        models = {}


@app.on_event("startup")
async def startup_event():
    """Run on startup."""
    init_model()


# ════════════════════════════════════════════════════════════════
# PASSAGE SPLITTING (für die Inferenz)
# ════════════════════════════════════════════════════════════════
def split_passages(text: str, max_words: int = 220, min_words: int = 30) -> list:
    """
    Zerlege langen Eingabetext in absatzgroße Passagen, damit die Inferenz
    zur Trainingsverteilung passt. Kurze Eingaben bleiben ein einzelnes Stück.
    """
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    passages, buf, n = [], [], 0
    for s in sentences:
        w = s.split()
        if not w:
            continue
        if n + len(w) > max_words and buf:
            passages.append(" ".join(buf))
            buf, n = [], 0
        buf.extend(w)
        n += len(w)
    if buf:
        passages.append(" ".join(buf))

    good = [p for p in passages if len(p.split()) >= min_words]
    return good if good else [text.strip()]


# ════════════════════════════════════════════════════════════════
# BURSTINESS CALCULATION
# ════════════════════════════════════════════════════════════════
def calculate_burstiness(text: str) -> float:
    """
    Berechne Burstiness (Variation in Satzlängen).

    Hohe Burstiness = natürlicher Text (unterschiedliche Satzlängen)
    Niedrige Burstiness = KI-Text (einheitliche Satzlängen)

    Returns:
        float: Burstiness-Score (0 = einheitlich, 1+ = variabel)
    """
    # Split in Sätze
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 5]

    if len(sentences) < MIN_SENTENCES_FOR_BURSTINESS:
        logger.debug(f"Zu wenige Sätze ({len(sentences)}) für Burstiness")
        return 0.0

    # Satzlängen in Wörtern
    lengths = [len(s.split()) for s in sentences]
    if not lengths:
        return 0.0

    # Coefficient of Variation: stdev / mean
    avg_len = statistics.mean(lengths)
    if avg_len == 0:
        return 0.0

    stdev = statistics.stdev(lengths) if len(lengths) > 1 else 0.0
    burstiness = stdev / avg_len

    return round(burstiness, 4)


# ════════════════════════════════════════════════════════════════
# HEATMAP GENERATION
# ════════════════════════════════════════════════════════════════
AI_SENTENCE_THRESHOLD = 0.5  # Ab wann ein Satz als KI-verdächtig gilt

def generate_heatmap(input_text: str, lang: str) -> str:
    """
    Generiere HTML-Heatmap basierend auf ML-Konfidenz pro Satz.

    - Rot (hi): Satz wurde vom Modell als KI-generiert eingestuft (proba > AI_SENTENCE_THRESHOLD, aktuell 0.5)
    - Normal: Satz klingt menschlich
    """
    vectorizer, clf = models.get(lang, (None, None))
    # Sätze + zugehörige Satzzeichen trennen
    parts = re.split(r'([.!?]+\s*)', input_text)
    html_text = ""

    for i in range(0, len(parts) - 1, 2):
        sentence = parts[i].strip()
        punctuation = parts[i + 1] if i + 1 < len(parts) else ""

        if not sentence:
            html_text += punctuation
            continue

        # Satz zu kurz für sinnvolle Analyse → nicht markieren
        if len(sentence.split()) < 4:
            html_text += f"{sentence}{punctuation}"
            continue

        try:
            x = vectorizer.transform([sentence])
            proba = float(clf.predict_proba(x)[0][1])
        except Exception as e:
            logger.warning(f"Heatmap: Fehler bei Satz-Analyse: {e}")
            html_text += f"{sentence}{punctuation}"
            continue

        if proba > AI_SENTENCE_THRESHOLD:
            # Intensität der Rotfärbung je nach Konfidenz (Schwellwert–100% → leicht bis stark)
            intensity = int((proba - AI_SENTENCE_THRESHOLD) / (1 - AI_SENTENCE_THRESHOLD) * 255)
            color = f"rgba(255, {255 - intensity}, {255 - intensity}, 0.4)"
            html_text += (
                f'<span class="hi" style="background-color:{color}" '
                f'title="KI-Konfidenz: {round(proba * 100)}%">'
                f'{sentence}</span>{punctuation}'
            )
        else:
            html_text += f"{sentence}{punctuation}"

    return html_text if html_text else input_text
# ════════════════════════════════════════════════════════════════
# MAIN ANALYSIS ENDPOINT
# ════════════════════════════════════════════════════════════════
def run_analysis(text: str, lang: str = "auto") -> dict:
    text = text.strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Kein Text zum Analysieren bereitgestellt"
        )

    if lang == "auto":
        lang = detect_language(text)
    lang = lang if lang in ("de", "en") else "en"

    logger.info(f"Analysiere Text ({len(text)} Zeichen, Sprache={lang})")

    try:
        burstiness = calculate_burstiness(text)

        vectorizer, clf = models.get(lang, (None, None))

        if vectorizer is not None and clf is not None:
            passages = split_passages(text)
            x = vectorizer.transform(passages)

            try:
                proba = float(clf.predict_proba(x)[:, 1].mean())
            except Exception as e:
                logger.warning(f"Fehler bei predict_proba: {e}")
                pred = int(clf.predict(x)[0])
                proba = 0.8 if pred == 1 else 0.2

            natural_score = min(1.0, burstiness)
            ai_from_model = proba
            ai_from_burstiness = 1 - natural_score

            ai_probability = (MODEL_WEIGHT * ai_from_model) + (BURSTINESS_WEIGHT * ai_from_burstiness)
        else:
            logger.warning(f"Kein Modell für [{lang}], verwende Fallback (nur Burstiness)")
            natural_score = min(1.0, burstiness)
            ai_probability = 1 - natural_score

        heatmap_text = generate_heatmap(text, lang)

        ai_score = round(ai_probability * 100, 2)
        human_score = round(100 - ai_score, 2)

        logger.info(f"✓ Analyse fertig [{lang}]: KI={ai_score}%, Mensch={human_score}%")

        return {
            "ai_score": ai_score,
            "human_score": human_score,
            "burstiness": burstiness,
            "heatmap_text": heatmap_text,
            "detected_lang": lang,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"✗ Analyse fehlgeschlagen: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Analyse fehlgeschlagen: {str(e)}"
        )


# ════════════════════════════════════════════════════════════════
# FILE TEXT EXTRACTION
# ════════════════════════════════════════════════════════════════
ALLOWED_EXTENSIONS = (".txt", ".docx")
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def extract_text_from_file(filename: str, content: bytes) -> str:
    """
    Extrahiere reinen Text aus einer hochgeladenen Datei.

    Unterstützt:
        .txt  – als UTF-8 (Fallback latin-1) dekodiert
        .docx – Absätze via python-docx ausgelesen
    """
    ext = os.path.splitext(filename)[1].lower()

    if ext == ".txt":
        try:
            return content.decode("utf-8")
        except UnicodeDecodeError:
            return content.decode("latin-1", errors="ignore")

    if ext == ".docx":
        try:
            from docx import Document
        except ImportError:
            raise HTTPException(
                status_code=500,
                detail="python-docx ist nicht installiert"
            )
        try:
            document = Document(io.BytesIO(content))
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Datei konnte nicht als .docx gelesen werden"
            )
        return "\n".join(p.text for p in document.paragraphs)

    raise HTTPException(
        status_code=400,
        detail=f"Nicht unterstütztes Dateiformat: {ext or 'unbekannt'}"
    )


# ════════════════════════════════════════════════════════════════
# MAIN ANALYSIS ENDPOINTS
# ════════════════════════════════════════════════════════════════
@app.post("/api/getAnalyse", response_model=AnalysisResponse)
def analyse(request: AnalyseRequest) -> dict:
    """Analysiere eingegebenen Text auf KI-generierte Inhalte."""
    return run_analysis(request.text, request.lang)


@app.post("/api/uploadFile", response_model=AnalysisResponse)
async def analyse_file(file: UploadFile = File(...), lang: str = "auto") -> dict:
    """Analysiere eine hochgeladene Datei (.txt oder .docx) auf KI-Inhalte."""
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Nur {', '.join(ALLOWED_EXTENSIONS)} werden unterstützt"
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Datei ist zu groß (max. 5 MB)"
        )

    logger.info(f"Datei empfangen: {filename} ({len(content)} Bytes)")
    text = extract_text_from_file(filename, content)
    return run_analysis(text, lang)


# ════════════════════════════════════════════════════════════════
# HEALTH CHECK
# ════════════════════════════════════════════════════════════════
@app.get("/api/health")
def health_check():
    """Check API health."""
    return {
        "status": "healthy",
        "models_loaded": list(models.keys()),
        "api_version": "1.0.0"
    }


# ════════════════════════════════════════════════════════════════
# ROOT ENDPOINT (für Testing)
# ════════════════════════════════════════════════════════════════
@app.get("/api/")
def root():
    """API Info."""
    return {
        "name": "Text Analysis API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/api/health",
            "analyse": "/api/getAnalyse (POST)",
            "docs": "/docs"
        }
    }


if __name__ == "__main__":
    import uvicorn

    logger.info("Starte FastAPI Server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)