from fastapi import FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import os
import sys
import statistics
import re
import logging
from sqlalchemy import text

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
MODEL_WEIGHT = 0.7
BURSTINESS_WEIGHT = 0.3
MIN_SENTENCES_FOR_BURSTINESS = 3

# ════════════════════════════════════════════════════════════════
# FASTAPI SETUP
# ════════════════════════════════════════════════════════════════
app = FastAPI(
    title="Text Analysis API",
    description="Detect AI-generated content and plagiarism",
    version="1.0.0"
)

# Restrictive CORS (ändern für Production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Auf spezifische Domains ändern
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
    matches: list[SimilarityMatch] = []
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
# SIMILARITY MATCHING
# ════════════════════════════════════════════════════════════════
def get_similarity_matches(input_text: str, top_n: int = 3) -> list[dict]:
    """
    Finde ähnliche Dokumente aus der Datenbank.
    """
    if vectorizer is None:
        logger.warning("Vectorizer nicht initialisiert")
        return []

    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                                       SELECT pan_id, content
                                       FROM documents
                                       WHERE doc_type = 'source'
                                       LIMIT 100
                                       """))
            docs = result.fetchall()
    except Exception as e:
        logger.error(f"DB-Abfrage fehlgeschlagen: {e}")
        return []

    if not docs:
        logger.debug("Keine Dokumente in der DB gefunden")
        return []

    try:
        input_vec = vectorizer.transform([input_text])
        matches = []

        for doc_id, content in docs:
            doc_vec = vectorizer.transform([content])
            # Cosine Similarity für normalisierte Vektoren
            similarity = (input_vec * doc_vec.T).toarray()[0][0]

            if similarity > SIMILARITY_THRESHOLD:
                matches.append({
                    "name": f"{doc_id}.txt",
                    "score": round(similarity * 100, 2)
                })

        matches.sort(key=lambda x: x["score"], reverse=True)
        logger.debug(f"Gefundene Matches: {len(matches)}, Top {top_n}")
        return matches[:top_n]

    except Exception as e:
        logger.error(f"Ähnlichkeitsabfrage fehlgeschlagen: {e}")
        return []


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
        elif word_count < SHORT_SENTENCE_THRESHOLD and word_count > 0:
            html_text += f'<span class="md">{sentence}</span>{punctuation}'
        else:
            html_text += f'{sentence}{punctuation}'

    return html_text if html_text else input_text


# ════════════════════════════════════════════════════════════════
# MAIN ANALYSIS ENDPOINT
# ════════════════════════════════════════════════════════════════
@app.post("/api/getAnalyse", response_model=AnalysisResponse)
def analyse(request: AnalyseRequest) -> dict:
    """
    Analysiere Text auf KI-generierte Inhalte und Plagiarismus.

    Returns:
        ai_score: KI-Wahrscheinlichkeit (0-100%)
        human_score: Mensch-Wahrscheinlichkeit (0-100%)
        burstiness: Satzlängen-Variation (für Debugging)
        heatmap_text: HTML mit Highlights
        matches: Ähnliche Dokumente
    """
    text = request.text.strip()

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
            X = vectorizer.transform([text])

            # Prediction & Probability
            try:
                proba = clf.predict_proba(X)[0][1]  # Wahrscheinlichkeit für KI (Klasse 1)
                logger.debug(f"Modell proba: {proba:.4f}")
            except Exception as e:
                logger.warning(f"Fehler bei predict_proba: {e}")
                pred = int(clf.predict(X)[0])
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
            ai_from_burstiness = 1 - natural_score  # 0-1: niedrig wenn natürlich

            # Kombinieren: 70% Modell, 30% Burstiness
            ai_probability = (MODEL_WEIGHT * ai_from_model) + (BURSTINESS_WEIGHT * ai_from_burstiness)

            logger.debug(f"KI von Modell: {ai_from_model:.4f}")
            logger.debug(f"KI von Burstiness: {ai_from_burstiness:.4f}")
            logger.debug(f"Kombiniert: {ai_probability:.4f}")

        else:
            logger.warning("Modell nicht geladen, verwende Fallback (nur Burstiness)")
            natural_score = min(1.0, burstiness)
            ai_probability = 1 - natural_score

        # ════ SCHRITT 3: Ähnlichkeitsmatches suchen ════
        matches = get_similarity_matches(text)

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
            "matches": matches
        }

    except Exception as e:
        logger.error(f"✗ Analyse fehlgeschlagen: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Analyse fehlgeschlagen: {str(e)}"
        )


# ════════════════════════════════════════════════════════════════
# HEALTH CHECK
# ════════════════════════════════════════════════════════════════
@app.get("/health")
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
@app.get("/")
def root():
    """API Info."""
    return {
        "name": "Text Analysis API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "analyse": "/api/getAnalyse (POST)",
            "docs": "/docs"
        }
    }


if __name__ == "__main__":
    import uvicorn

    logger.info("Starte FastAPI Server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)