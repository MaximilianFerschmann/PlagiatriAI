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
from model import load_model, MODEL_PATH, get_engine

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
# DATA MODELS
# ════════════════════════════════════════════════════════════════
class AnalyseRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text zum Analysieren")


class SimilarityMatch(BaseModel):
    name: str
    score: float


class AnalysisResponse(BaseModel):
    ai_score: float = Field(..., ge=0, le=100, description="KI-Wahrscheinlichkeit in %")
    human_score: float = Field(..., ge=0, le=100, description="Mensch-Wahrscheinlichkeit in %")
    heatmap_text: str
    burstiness: float = Field(..., description="Debug: Burstiness-Score")


# ════════════════════════════════════════════════════════════════
# GLOBAL STATE
# ════════════════════════════════════════════════════════════════
vectorizer = None
clf = None
engine = get_engine()


def init_model():
    """Initialisiere Modell beim Startup."""
    global vectorizer, clf

    if os.path.exists(MODEL_PATH):
        try:
            vectorizer, clf = load_model()
            logger.info("✓ Modell erfolgreich geladen")
        except Exception as e:
            logger.error(f"✗ Fehler beim Laden des Modells: {e}")
            vectorizer, clf = None, None
    else:
        logger.warning(f"⚠ Modelldatei nicht gefunden: {MODEL_PATH}")
        vectorizer, clf = None, None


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
def generate_heatmap(input_text: str) -> str:
    """
    Generiere HTML-Heatmap mit farbigen Highlights.

    - Rote Highlights (hi): Lange Sätze (>15 Wörter)
    - Orange Highlights (md): Kurze Sätze (3-5 Wörter)
    - Normal: Sätze mittlerer Länge
    """
    sentences = re.split(r'([.!?]+\s*)', input_text)
    html_text = ""

    for i in range(0, len(sentences) - 1, 2):
        sentence = sentences[i]
        punctuation = sentences[i + 1] if i + 1 < len(sentences) else ""

        word_count = len(sentence.split())

        if word_count > LONG_SENTENCE_THRESHOLD:
            html_text += f'<span class="hi">{sentence}</span>{punctuation}'
        elif SHORT_SENTENCE_THRESHOLD > word_count > 0:
            html_text += f'<span class="md">{sentence}</span>{punctuation}'
        else:
            html_text += f'{sentence}{punctuation}'

    return html_text if html_text else input_text


# ════════════════════════════════════════════════════════════════
# MAIN ANALYSIS ENDPOINT
# ════════════════════════════════════════════════════════════════
def run_analysis(text: str) -> dict:
    """
    Analysiere Text auf KI-generierte Inhalte.

    Gemeinsame Logik für den Text- und den Datei-Endpoint.

    Returns:
        ai_score: KI-Wahrscheinlichkeit (0-100%)
        human_score: Mensch-Wahrscheinlichkeit (0-100%)
        burstiness: Satzlängen-Variation (für Debugging)
        heatmap_text: HTML mit Highlights
    """
    text = text.strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Kein Text zum Analysieren bereitgestellt"
        )

    logger.info(f"Analysiere Text ({len(text)} Zeichen)")

    try:
        # ════ SCHRITT 1: Burstiness berechnen ════
        burstiness = calculate_burstiness(text)
        logger.debug(f"Burstiness: {burstiness}")

        # ════ SCHRITT 2: KI-Score mit Modell berechnen ════
        if vectorizer is not None and clf is not None:
            # Lange Eingaben in Passagen zerlegen und KI-Wahrscheinlichkeit
            # mitteln -> passt zur Trainingsverteilung (kurze Passagen).
            passages = split_passages(text)
            x = vectorizer.transform(passages)

            # Prediction & Probability
            try:
                proba = float(clf.predict_proba(x)[:, 1].mean())  # mittlere KI-Wahrscheinlichkeit
                logger.debug(f"Modell proba ({len(passages)} Passagen): {proba:.4f}")
            except Exception as e:
                logger.warning(f"Fehler bei predict_proba: {e}")
                pred = int(clf.predict(x)[0])
                proba = 0.8 if pred == 1 else 0.2
                logger.debug(f"Fallback proba: {proba}")

            # ════ SCORE BERECHNUNG ════
            # WICHTIG: Logik korrekt!
            # - proba (0-1): Wahrscheinlichkeit für KI vom Modell
            # - burstiness (0-∞): Variation in Satzlängen
            # - Niedrige burstiness = KI-ähnlich
            # - Hohe burstiness = natürlich

            natural_score = min(1.0, burstiness)  # Cap bei 1.0
            ai_from_model = proba  # 0-1
            ai_from_burstiness = 1 - natural_score  # 0-1

            # Kombinieren: 70% Modell, 30% Burstiness
            ai_probability = (MODEL_WEIGHT * ai_from_model) + (BURSTINESS_WEIGHT * ai_from_burstiness)

            logger.debug(f"KI von Modell: {ai_from_model:.4f}")
            logger.debug(f"KI von Burstiness: {ai_from_burstiness:.4f}")
            logger.debug(f"Kombiniert: {ai_probability:.4f}")

        else:
            logger.warning("Modell nicht geladen, verwende Fallback (nur Burstiness)")
            natural_score = min(1.0, burstiness)
            ai_probability = 1 - natural_score

        # ════ SCHRITT 4: Heatmap generieren ════
        heatmap_text = generate_heatmap(text)

        # ════ SCHRITT 5: Scores normalisieren (0-100) ════
        ai_score = round(ai_probability * 100, 2)
        human_score = round(100 - ai_score, 2)

        logger.info(f"✓ Analyse fertig: KI={ai_score}%, Mensch={human_score}%")

        return {
            "ai_score": ai_score,
            "human_score": human_score,
            "burstiness": burstiness,
            "heatmap_text": heatmap_text,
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
    return run_analysis(request.text)


@app.post("/api/uploadFile", response_model=AnalysisResponse)
async def analyse_file(file: UploadFile = File(...)) -> dict:
    """
    Analysiere eine hochgeladene Datei (.txt oder .docx) auf KI-Inhalte.

    Die Text-Extraktion passiert im Backend, damit für beide Formate
    nur ein Analyse-Pfad existiert.
    """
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
    return run_analysis(text)


# ════════════════════════════════════════════════════════════════
# HEALTH CHECK
# ════════════════════════════════════════════════════════════════
@app.get("/api/health")
def health_check():
    """Check API health."""
    return {
        "status": "healthy",
        "model_loaded": vectorizer is not None and clf is not None,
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