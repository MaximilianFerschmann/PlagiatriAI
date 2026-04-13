from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import sys

# Add current directory to sys.path to import local modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from model import load_model, MODEL_PATH

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalyseRequest(BaseModel):
    text: str

# Global variables for model and vectorizer
vectorizer = None
clf = None

def init_model():
    global vectorizer, clf
    if os.path.exists(MODEL_PATH):
        try:
            vectorizer, clf = load_model()
            print("Modell erfolgreich geladen.")
        except Exception as e:
            print(f"Fehler beim Laden des Modells: {e}")
    else:
        print(f"Modelldatei nicht gefunden: {MODEL_PATH}. Bitte trainiere das Modell zuerst.")

@app.on_event("startup")
async def startup_event():
    init_model()

import statistics
import re

def calculate_burstiness(text: str):
    # Einfache Segmentierung in Sätze
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 5]
    
    if len(sentences) < 2:
        return 0.0
        
    lengths = [len(s.split()) for s in sentences]
    if not lengths:
        return 0.0
        
    avg_len = sum(lengths) / len(lengths)
    if avg_len == 0:
        return 0.0
        
    # Varianz der Satzlängen (Standardabweichung)
    # Höhere Burstiness = eher Menschlich
    # Niedrige Burstiness (sehr gleichförmig) = eher KI
    stdev = statistics.stdev(lengths) if len(lengths) > 1 else 0.0
    
    # Normalisierter Score (einfaches Beispiel)
    return round(stdev / avg_len, 4) if avg_len > 0 else 0.0

@app.post("/api/getAnalyse")
def analyse(request: AnalyseRequest):
    if not request.text.strip():
        return {"error": "Kein Text zum Analysieren bereitgestellt."}

    burstiness = calculate_burstiness(request.text)
    
    # KI-Indikator basierend auf Burstiness
    # Typischerweise haben KI-Texte eine niedrigere Burstiness (< 0.5)
    ai_heuristic_score = 1.0 if burstiness < 0.4 else 0.0

    if vectorizer is None or clf is None:
        # Mock-Analyse + Burstiness
        return {
            "message": "Backend läuft (Mock-Modus)",
            "prediction": "KI-Verdacht (Niedrige Burstiness)" if ai_heuristic_score > 0 else "Menschlich (Burstiness)",
            "burstiness": burstiness,
            "score": ai_heuristic_score,
            "warning": "Kein trainiertes Modell gefunden. Heuristiken werden verwendet."
        }

    X = vectorizer.transform([request.text])
    prediction = int(clf.predict(X)[0])
    
    # Wahrscheinlichkeiten
    try:
        proba = clf.predict_proba(X)[0][prediction]
    except:
        proba = 1.0

    # Kombinierter Score (einfach gewichtet)
    combined_score = (0.7 * prediction) + (0.3 * ai_heuristic_score)
    
    result_map = {
        0: "Menschlich (Source)",
        1: "Plagiat / KI-Verdacht (Suspicious)"
    }

    return {
        "prediction": result_map.get(1 if combined_score > 0.5 else 0),
        "confidence": round(float(proba), 4),
        "burstiness": burstiness,
        "score": round(combined_score, 2)
    }