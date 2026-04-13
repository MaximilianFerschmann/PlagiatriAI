from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import sys
import statistics
import re
from sqlalchemy import text

# Add current directory to sys.path to import local modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from model import load_model, MODEL_PATH, get_engine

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
engine = get_engine()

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

def calculate_burstiness(text: str):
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
        
    stdev = statistics.stdev(lengths) if len(lengths) > 1 else 0.0
    return round(stdev / avg_len, 4) if avg_len > 0 else 0.0

def get_similarity_matches(input_text, top_n=3):
    if vectorizer is None:
        return []
        
    # Get a few documents from the database to compare
    # In a production app, we would use a vector database or a more efficient search
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT pan_id, content FROM documents WHERE doc_type = 'source' LIMIT 100"))
            docs = result.fetchall()
    except Exception as e:
        print(f"Fehler bei DB-Abfrage: {e}")
        return []

    if not docs:
        return []

    input_vec = vectorizer.transform([input_text])
    matches = []
    
    for doc_id, content in docs:
        doc_vec = vectorizer.transform([content])
        # Cosine similarity for normalized vectors is just the dot product
        similarity = (input_vec * doc_vec.T).toarray()[0][0]
        if similarity > 0.05: # Threshold
            matches.append({"name": f"{doc_id}.txt", "score": round(similarity * 100, 2)})
            
    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches[:top_n]

def generate_heatmap(input_text):
    # Simple heatmap: highlight sentences with low burstiness or long sentences
    sentences = re.split(r'([.!?]+\s*)', input_text)
    html_text = ""
    
    for i in range(0, len(sentences)-1, 2):
        sentence = sentences[i]
        punctuation = sentences[i+1] if i+1 < len(sentences) else ""
        
        words = sentence.split()
        if len(words) > 15: # Arbitrary threshold for long sentences
            html_text += f'<span class="hi">{sentence}</span>{punctuation}'
        elif len(words) < 5 and len(words) > 0: # Very short sentences
            html_text += f'<span class="md">{sentence}</span>{punctuation}'
        else:
            html_text += f'{sentence}{punctuation}'
            
    return html_text if html_text else input_text

@app.post("/api/getAnalyse")
def analyse(request: AnalyseRequest):
    if not request.text.strip():
        return {"error": "Kein Text zum Analysieren bereitgestellt."}

    burstiness = calculate_burstiness(request.text)
    
    # AI Score based on model and burstiness
    ki_score = 0.0
    if vectorizer is not None and clf is not None:
        X = vectorizer.transform([request.text])
        prediction = int(clf.predict(X)[0])
        try:
            proba = clf.predict_proba(X)[0][1] # Probability of being suspicious
        except:
            proba = 0.8 if prediction == 1 else 0.2
            
        # Combine model probability with burstiness (low burstiness -> higher AI score)
        burstiness_factor = max(0, 1 - burstiness)
        ki_score = (0.7 * proba) + (0.3 * burstiness_factor)
    else:
        # Fallback if model not loaded
        burstiness_factor = max(0, 1 - burstiness)
        ki_score = burstiness_factor

    # Plagiarism Score and Matches
    matches = get_similarity_matches(request.text)
    plagiat_score = matches[0]["score"] if matches else 0.0
    
    # Normalize scores to 0-100
    ki_score_pct = round(ki_score * 100, 2)
    
    return {
        "plagiat_score": plagiat_score,
        "ki_score": ki_score_pct,
        "heatmap_text": generate_heatmap(request.text),
        "matches": matches
    }