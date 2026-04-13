import os
import pickle
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.linear_model import SGDClassifier
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.metrics import accuracy_score, classification_report



MODEL_PATH = os.path.join("backend", "model.pkl")
CHUNK_SIZE = 1000
CLASSES    = [0, 1]

LABEL_MAP = {
    "source":     0,
    "suspicious": 1
}

DB_URL = "mysql+pymysql://root:MyPass123!@localhost/plagiatriai"


def get_engine():
    return create_engine(DB_URL)


def train_incremental():
    engine = get_engine()

    with engine.connect() as conn:
        total = conn.execute(text("""
            SELECT COUNT(*) FROM documents
            WHERE doc_type IN ('source', 'suspicious')
              AND content IS NOT NULL
        """)).scalar()

    print(f"{total} Texte gefunden, CHUNK_SIZE = {CHUNK_SIZE}")
    print("Starte Incremental Training ...\n")

    vectorizer = HashingVectorizer(
        ngram_range    = (1, 2),
        alternate_sign = False,
        n_features     = 2 ** 18
    )

    model = SGDClassifier(
        loss         = "log_loss",
        max_iter     = 1,
        random_state = 42
    )

    eval_texts  = []
    eval_labels = []

    offsets = list(range(0, total, CHUNK_SIZE))

    for i, offset in enumerate(offsets):
        is_last_chunk = (i == len(offsets) - 1)
        print("Starting for offset:", offset)
        query = f"""
            SELECT doc_type, content
            FROM   documents
            WHERE  doc_type IN ('source', 'suspicious')
              AND  content IS NOT NULL
            LIMIT  {CHUNK_SIZE} OFFSET {offset}
        """
        chunk = pd.read_sql(query, engine)
        print("Query read")

        chunk["label"] = chunk["doc_type"].map(LABEL_MAP)
        chunk = chunk.dropna(subset=["label"])

        texts  = chunk["content"].astype(str).tolist()
        labels = chunk["label"].astype(int).tolist()

        if is_last_chunk:
            eval_texts  = texts
            eval_labels = labels
        print("Vektorisiren ...")


        X = vectorizer.transform(texts)
        model.partial_fit(X, labels, classes=CLASSES)
        print("Vektorisiren abgeschlossen!...")


        del chunk, texts, labels, X # Chunk aus ram entfernen -> geringerer RAM verbrauch

        processed = min(offset + CHUNK_SIZE, total)
        print(f"  Trainiert: {processed}/{total} Texte")

    print(f"\n\nTraining abgeschlossen!")

    print("\n── Evaluation (letzter Chunk) ──────────────")
    if len(eval_texts) > 0:
        X_eval = vectorizer.transform(eval_texts)
        y_pred = model.predict(X_eval)
        print(f"Accuracy: {accuracy_score(eval_labels, y_pred):.2%}\n")
        unique_labels = sorted(list(set(eval_labels)))
        target_names = ["Mensch (source)", "KI (suspicious)"]
        # Only use target names that are actually present in the eval set if needed
        # but classification_report usually wants all target names if possible.
        # If only one class is present, we handle it:
        labels_to_show = [0, 1]
        try:
            print(classification_report(
                eval_labels, y_pred,
                labels=labels_to_show,
                target_names=target_names
            ))
        except Exception as e:
            print(f"Evaluation konnte nicht vollständig gedruckt werden: {e}")
    else:
        print("Keine Evaluationsdaten im letzten Chunk.")

    return vectorizer, model



def save_model(vectorizer, model, path=MODEL_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump({"vectorizer": vectorizer, "model": model}, f)
    print(f"Modell gespeichert: {path}")

def load_model(path=MODEL_PATH):
    with open(path, "rb") as f:
        data = pickle.load(f)
    return data["vectorizer"], data["model"]


if __name__ == "__main__":
    vectorizer, model = train_incremental()
    save_model(vectorizer, model)
    print("\nFertig! Du kannst jetzt app.py starten.")