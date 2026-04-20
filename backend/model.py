import os
import pickle
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.linear_model import SGDClassifier
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, roc_auc_score
import numpy as np

MODEL_PATH = os.path.join("backend", "model.pkl")
CHUNK_SIZE = 1000
CLASSES = [0, 1]

LABEL_MAP = {
    "source": 0,  # Mensch
    "suspicious": 1  # KI
}

DB_URL = "mysql+pymysql://root:MyPass123!@127.0.0.1/plagiatriai"


def get_engine():
    return create_engine(DB_URL)


def train_incremental():
    engine = get_engine()

    with engine.connect() as conn:
        total = conn.execute(text("""
                                  SELECT COUNT(*)
                                  FROM documents
                                  WHERE doc_type IN ('source', 'suspicious')
                                    AND content IS NOT NULL
                                  """)).scalar()

        label_dist = conn.execute(text("""
                                       SELECT doc_type, COUNT(*) as count
                                       FROM documents
                                       WHERE doc_type IN ('source', 'suspicious')
                                         AND content IS NOT NULL
                                       GROUP BY doc_type
                                       """)).fetchall()

    print(f"\n{'=' * 60}")
    print(f"TRAINING KONFIGURATION")
    print(f"{'=' * 60}")
    print(f"Total Texte: {total}")
    print(f"Chunk Size: {CHUNK_SIZE}")
    print(f"Anzahl Chunks: {(total + CHUNK_SIZE - 1) // CHUNK_SIZE}")

    print(f"\nLabel-Verteilung in Datenbank:")
    for doc_type, count in label_dist:
        percentage = (count / total) * 100
        print(f"  {doc_type}: {count} ({percentage:.1f}%)")
    print(f"{'=' * 60}\n")

    vectorizer = HashingVectorizer(
        ngram_range=(1, 2),
        alternate_sign=False,
        n_features=2 ** 18,
        norm='l2',
        lowercase=True,
    )

    model = SGDClassifier(
        loss="log_loss",
        max_iter=5,
        random_state=42,
        warm_start=True,
        early_stopping=False,
        n_jobs=-1,
        verbose=0,
        eta0=0.01,
        alpha=1e-4,
        class_weight='balanced'
    )

    eval_texts = []
    eval_labels = []

    offsets = list(range(0, total, CHUNK_SIZE))

    print(f"Starte Incremental Training mit {len(offsets)} Chunks...\n")

    for i, offset in enumerate(offsets):
        is_last_chunk = (i == len(offsets) - 1)

        print(f"[Chunk {i + 1}/{len(offsets)}] Offset: {offset}")

        # ← HAUPTÄNDERUNG: ORDER BY RAND() hinzugefügt!
        query = f"""
            SELECT doc_type, content
            FROM documents
            WHERE doc_type IN ('source', 'suspicious')
              AND content IS NOT NULL
            ORDER BY RAND()
            LIMIT {CHUNK_SIZE} OFFSET {offset}
        """

        try:
            chunk = pd.read_sql(query, engine)
            print(f"  → {len(chunk)} Texte geladen")
        except Exception as e:
            print(f"  ✗ Fehler beim Laden: {e}")
            continue


        chunk["label"] = chunk["doc_type"].map(LABEL_MAP)
        chunk = chunk.dropna(subset=["label"])

        label_counts = chunk["label"].value_counts()
        print(f"  → Label-Verteilung: {dict(label_counts)}")

        texts = chunk["content"].astype(str).tolist()
        labels = chunk["label"].astype(int).tolist()


        if is_last_chunk:
            eval_texts = texts
            eval_labels = labels
            print(f"  → Nutze als Evaluation-Set ({len(eval_texts)} Texte)")

        print(f"  → Vektorisiere...")
        X = vectorizer.transform(texts)
        print(f"    Features: {X.shape[1]}, Samples: {X.shape[0]}")

        print(f"  → Training (max_iter=5, class_weight='balanced')...")
        try:
            model.partial_fit(X, labels, classes=CLASSES)
            print(f"  ✓ Training erfolgreich")
        except Exception as e:
            print(f"  ✗ Fehler beim Training: {e}")
            continue

        del chunk, texts, labels, X

        processed = min(offset + CHUNK_SIZE, total)
        print(f"  → Fortschritt: {processed}/{total} ({100 * processed / total:.1f}%)\n")

    print(f"\n{'=' * 60}")
    print(f"TRAINING ABGESCHLOSSEN")
    print(f"{'=' * 60}\n")


    print(f"Evaluiere auf letztem Chunk ({len(eval_texts)} Texte)...\n")

    if len(eval_texts) > 0:
        X_eval = vectorizer.transform(eval_texts)
        y_pred = model.predict(X_eval)
        y_proba = model.predict_proba(X_eval)

        accuracy = accuracy_score(eval_labels, y_pred)

        print(f"{'=' * 60}")
        print(f"EVALUATIONS-METRIKEN")
        print(f"{'=' * 60}")
        print(f"\nAccuracy: {accuracy:.2%}")

        try:
            roc_auc = roc_auc_score(eval_labels, y_proba[:, 1])
            print(f"ROC-AUC Score: {roc_auc:.4f}")
        except Exception as e:
            print(f"ROC-AUC konnte nicht berechnet werden: {e}")

        print(f"\nVerwirrungsmatrix:")
        cm = confusion_matrix(eval_labels, y_pred)
        print(cm)

        if cm.size == 4:
            tn, fp, fn, tp = cm.ravel()
            print(f"\n  TN (Richtig Negativ): {tn}")
            print(f"  FP (Falsch Positiv):  {fp}")
            print(f"  FN (Falsch Negativ):  {fn}")
            print(f"  TP (Richtig Positiv): {tp}")

        print(f"\nClassification Report:")
        try:
            print(classification_report(
                eval_labels,
                y_pred,
                labels=[0, 1],
                target_names=["Mensch (source)", "KI (suspicious)"],
                digits=4
            ))
        except Exception as e:
            print(f"Fehler beim Report: {e}")

        print(f"\nWahrscheinlichkeitsverteilung (Confidence):")
        human_ai_proba = y_proba[np.array(eval_labels) == 0, 1]
        ai_ai_proba = y_proba[np.array(eval_labels) == 1, 1]

        print(f"  Human-Texte (Label 0) - Proba für KI:")
        print(f"    Mean: {human_ai_proba.mean():.4f}")
        print(f"    Std:  {human_ai_proba.std():.4f}")
        print(f"    Min:  {human_ai_proba.min():.4f}, Max: {human_ai_proba.max():.4f}")

        print(f"  KI-Texte (Label 1) - Proba für KI:")
        print(f"    Mean: {ai_ai_proba.mean():.4f}")
        print(f"    Std:  {ai_ai_proba.std():.4f}")
        print(f"    Min:  {ai_ai_proba.min():.4f}, Max: {ai_ai_proba.max():.4f}")

        print(f"\n{'=' * 60}")
        print(f"THRESHOLD-ANALYSE")
        print(f"{'=' * 60}")

        thresholds = [0.3, 0.5, 0.7, 0.9]
        for thresh in thresholds:
            y_pred_thresh = (y_proba[:, 1] >= thresh).astype(int)
            acc_thresh = accuracy_score(eval_labels, y_pred_thresh)
            print(f"Threshold {thresh}: Accuracy = {acc_thresh:.2%}")

    else:
        print("⚠ Keine Evaluationsdaten verfügbar!")

    return vectorizer, model


def save_model(vectorizer, model, path=MODEL_PATH):
    """Speichere Vectorizer und Modell."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump({"vectorizer": vectorizer, "model": model}, f)

    file_size = os.path.getsize(path) / (1024 * 1024)
    print(f"\n✓ Modell gespeichert: {path} ({file_size:.2f} MB)")


def load_model(path=MODEL_PATH):
    """Lade Vectorizer und Modell."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Model file not found: {path}")

    with open(path, "rb") as f:
        data = pickle.load(f)

    return data["vectorizer"], data["model"]


def test_model_locally(vectorizer, model):
    """Teste Modell mit lokalen Test-Texten."""
    print(f"\n{'=' * 60}")
    print(f"LOKALE TESTS")
    print(f"{'=' * 60}\n")

    test_cases = [
        ("Mensch",
         "Dies ist ein natürlich geschriebener Text. Er hat verschiedene Satzlängen. Manche Sätze sind kurz. Andere sind hingegen deutlich länger und ausführlicher geschrieben."),

        ("KI",
         "Die Implementierung dieses Systems ist grundlegend. Die Architektur dieses Systems ist innovativ. Die Skalierbarkeit dieses Systems ist beeindruckend."),
    ]

    for label, text in test_cases:
        X = vectorizer.transform([text])
        pred = model.predict(X)[0]
        proba = model.predict_proba(X)[0]

        pred_label = "Mensch" if pred == 0 else "KI"
        human_prob = proba[0] * 100
        ai_prob = proba[1] * 100

        print(f"Expected: {label}")
        print(f"Text: {text[:60]}...")
        print(f"Prediction: {pred_label}")
        print(f"  Mensch: {human_prob:.2f}%")
        print(f"  KI: {ai_prob:.2f}%")
        print()


if __name__ == "__main__":
    try:
        print("\n" + "=" * 60)
        print("PLAGIARISM DETECTION - MODEL TRAINING")
        print("=" * 60)

        vectorizer, model = train_incremental()
        save_model(vectorizer, model)
        test_model_locally(vectorizer, model)

        print("\n✓ Fertig! Du kannst jetzt app.py starten.")
        print("=" * 60 + "\n")

    except Exception as e:
        print(f"\n✗ Fehler beim Training: {e}")
        import traceback

        traceback.print_exc()