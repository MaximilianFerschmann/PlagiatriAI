import os
import pickle
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.linear_model import SGDClassifier
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, roc_auc_score
import numpy as np

MODEL_PATH = os.getenv("MODEL_PATH", os.path.join(os.path.dirname(__file__), "model.pkl"))
CHUNK_SIZE = 2000
CLASSES = [0, 1]

# Mensch vs. KI  (vorher fälschlich source/suspicious aus dem Plagiats-Korpus)
LABEL_MAP = {
    "human": 0,
    "ai": 1,
}

# Anteil der Daten, der als Hold-out-Test zurückgehalten wird (id % 100 < TEST_PCT)
TEST_PCT = 15

# Default to Docker service name 'mysql' if not specified
DB_URL = os.getenv("DB_URL", "mysql+pymysql://root:MyPass123!@mysql/plagiatriai")


def get_engine():
    return create_engine(DB_URL)


def build_vectorizer():
    return HashingVectorizer(
        ngram_range=(1, 2),
        alternate_sign=False,
        n_features=2 ** 18,
        norm="l2",
        lowercase=True,
    )


def train_incremental():
    engine = get_engine()

    with engine.connect() as conn:
        dist = conn.execute(text(
            "SELECT label, lang, COUNT(*) FROM samples GROUP BY label, lang ORDER BY label, lang"
        )).fetchall()

    if not dist:
        print("✗ Tabelle `samples` ist leer. Erst die Loader in Database_setUp/ ausführen.")
        return None, None

    print(f"\n{'=' * 60}\nTRAININGSDATEN (samples)\n{'=' * 60}")
    total = 0
    for label, lang, n in dist:
        print(f"  {label:6s} {lang}: {n}")
        total += n
    print(f"  GESAMT: {total}\n")

    # Balancierte Klassengewichte (dict, da 'balanced' bei partial_fit nicht geht)
    counts = {0: 0, 1: 0}
    for label, lang, n in dist:
        yy = LABEL_MAP.get(label)
        if yy is not None:
            counts[yy] += n
    n_lab = counts[0] + counts[1]
    class_weight = {c: n_lab / (2 * counts[c]) for c in (0, 1) if counts[c] > 0}
    print(f"Klassengewichte: {class_weight}")

    vectorizer = build_vectorizer()
    model = SGDClassifier(
        loss="log_loss",
        max_iter=5,
        random_state=42,
        warm_start=True,
        early_stopping=False,
        n_jobs=1,
        eta0=0.01,
        alpha=1e-4,
        class_weight=class_weight,   # gegen Restunwucht (z. B. wenig Deutsch-KI)
    )

    # ── Training: nur Trainingspartition (id % 100 >= TEST_PCT), gestreamt ──
    train_query = (
        "SELECT label, content FROM samples "
        f"WHERE MOD(id, 100) >= {TEST_PCT} ORDER BY RAND()"
    )
    print("Starte Incremental Training (partial_fit)...")
    n_seen = 0
    with engine.connect().execution_options(stream_results=True) as conn:
        for i, chunk in enumerate(pd.read_sql(text(train_query), conn, chunksize=CHUNK_SIZE)):
            chunk["y"] = chunk["label"].map(LABEL_MAP)
            chunk = chunk.dropna(subset=["y"])
            if chunk.empty:
                continue
            X = vectorizer.transform(chunk["content"].astype(str))
            y = chunk["y"].astype(int).values
            model.partial_fit(X, y, classes=CLASSES)
            n_seen += len(y)
            print(f"  [Chunk {i + 1}] +{len(y)} (gesamt {n_seen})", end="\r")
            del X, y, chunk
    print(f"\n✓ Training fertig: {n_seen} Trainings-Passagen.\n")

    evaluate(engine, vectorizer, model)
    return vectorizer, model


def _report(name, y_true, y_pred, y_proba):
    if len(y_true) == 0:
        print(f"  [{name}] keine Testdaten")
        return
    acc = accuracy_score(y_true, y_pred)
    line = f"  [{name:8s}] n={len(y_true):6d}  Accuracy={acc:.4f}"
    try:
        if len(set(y_true)) > 1:
            line += f"  ROC-AUC={roc_auc_score(y_true, y_proba):.4f}"
    except Exception:
        pass
    print(line)


def evaluate(engine, vectorizer, model):
    test_query = (
        "SELECT label, lang, content FROM samples "
        f"WHERE MOD(id, 100) < {TEST_PCT}"
    )
    df = pd.read_sql(text(test_query), engine)
    df["y"] = df["label"].map(LABEL_MAP)
    df = df.dropna(subset=["y"])
    if df.empty:
        print("⚠ Keine Testdaten.")
        return

    X = vectorizer.transform(df["content"].astype(str))
    y = df["y"].astype(int).values
    y_pred = model.predict(X)
    y_proba = model.predict_proba(X)[:, 1]

    print(f"{'=' * 60}\nEVALUATION (Hold-out {TEST_PCT}%)\n{'=' * 60}")
    _report("GESAMT", y, y_pred, y_proba)
    for lang in sorted(df["lang"].unique()):
        m = (df["lang"] == lang).values
        _report(lang, y[m], y_pred[m], y_proba[m])

    print("\nConfusion-Matrix (gesamt)  [Zeilen=wahr, Spalten=pred; 0=Mensch,1=KI]:")
    print(confusion_matrix(y, y_pred))
    print("\nClassification Report (gesamt):")
    print(classification_report(y, y_pred, labels=[0, 1],
                                target_names=["Mensch", "KI"], digits=4))


def save_model(vectorizer, model, path=MODEL_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump({"vectorizer": vectorizer, "model": model}, f)
    size = os.path.getsize(path) / (1024 * 1024)
    print(f"\n✓ Modell gespeichert: {path} ({size:.2f} MB)")


def load_model(path=MODEL_PATH):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Model file not found: {path}")
    with open(path, "rb") as f:
        data = pickle.load(f)
    return data["vectorizer"], data["model"]


def test_model_locally(vectorizer, model):
    print(f"\n{'=' * 60}\nLOKALE STICHPROBEN\n{'=' * 60}")
    cases = [
        ("DE Mensch", "Gestern war ich mit Freunden wandern. Der Aufstieg war ziemlich steil, "
                       "aber oben hatten wir eine super Aussicht. Danach gab es noch ein Eis."),
        ("DE KI", "Die Implementierung dieses Systems ist grundlegend. Die Architektur dieses "
                  "Systems ist innovativ. Die Skalierbarkeit dieses Systems ist beeindruckend."),
        ("EN Mensch", "honestly i had no idea what i was doing when i started but it kinda worked "
                      "out in the end, took me like three tries though lol"),
        ("EN KI", "In conclusion, leveraging synergistic frameworks enables organizations to "
                  "optimize their operational efficiency across multiple domains."),
    ]
    for label, txt in cases:
        X = vectorizer.transform([txt])
        p = model.predict_proba(X)[0]
        print(f"  {label:10s} -> Mensch {p[0]*100:5.1f}% | KI {p[1]*100:5.1f}%")


if __name__ == "__main__":
    try:
        print("\n" + "=" * 60)
        print("KI-TEXT-ERKENNUNG — TRAINING (Mensch vs. KI, DE+EN)")
        print("=" * 60)
        vectorizer, model = train_incremental()
        if vectorizer is not None:
            save_model(vectorizer, model)
            test_model_locally(vectorizer, model)
            print("\n✓ Fertig.")
    except Exception as e:
        print(f"\n✗ Fehler beim Training: {e}")
        import traceback
        traceback.print_exc()
