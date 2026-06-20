import os
import pickle
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.linear_model import SGDClassifier
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, roc_auc_score

MODEL_DIR = os.getenv("MODEL_DIR", os.path.dirname(__file__))
MODEL_PATH_DE = os.path.join(MODEL_DIR, "model_de.pkl")
MODEL_PATH_EN = os.path.join(MODEL_DIR, "model_en.pkl")
MODEL_PATHS = {"de": MODEL_PATH_DE, "en": MODEL_PATH_EN}
CHUNK_SIZE = 2000
CLASSES = [0, 1]
LANGS = ["de", "en"]

LABEL_MAP = {
    "human": 0,
    "ai": 1,
}

TEST_PCT = 15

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


def _train_lang(engine, lang, dist_rows):
    """Trainiert ein Modell für eine einzelne Sprache."""
    counts = {0: 0, 1: 0}
    for label, n in dist_rows:
        yy = LABEL_MAP.get(label)
        if yy is not None:
            counts[yy] += n
    n_lab = counts[0] + counts[1]
    if n_lab == 0:
        print(f"  ⚠ Keine Daten für Sprache '{lang}'")
        return None, None
    class_weight = {c: n_lab / (2 * counts[c]) for c in (0, 1) if counts[c] > 0}
    print(f"  Klassengewichte [{lang}]: {class_weight}")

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
        class_weight=class_weight,
    )

    train_query = (
        "SELECT label, content FROM samples "
        f"WHERE lang = :lang AND MOD(id, 100) >= {TEST_PCT} ORDER BY RAND()"
    )
    print(f"  Starte Training [{lang}]...")
    n_seen = 0
    with engine.connect().execution_options(stream_results=True) as conn:
        for i, chunk in enumerate(pd.read_sql(text(train_query), conn, params={"lang": lang}, chunksize=CHUNK_SIZE)):
            chunk["y"] = chunk["label"].map(LABEL_MAP)
            chunk = chunk.dropna(subset=["y"])
            if chunk.empty:
                continue
            X = vectorizer.transform(chunk["content"].astype(str))
            y = chunk["y"].astype(int).values
            model.partial_fit(X, y, classes=CLASSES)
            n_seen += len(y)
            print(f"    [Chunk {i + 1}] +{len(y)} (gesamt {n_seen})", end="\r")
            del X, y, chunk
    print(f"\n  ✓ Training [{lang}] fertig: {n_seen} Passagen.\n")
    return vectorizer, model


def train_incremental():
    engine = get_engine()

    with engine.connect() as conn:
        dist = conn.execute(text(
            "SELECT label, lang, COUNT(*) FROM samples GROUP BY label, lang ORDER BY label, lang"
        )).fetchall()

    if not dist:
        print("✗ Tabelle `samples` ist leer. Erst die Loader in Database_setUp/ ausführen.")
        return {}

    print(f"\n{'=' * 60}\nTRAININGSDATEN (samples)\n{'=' * 60}")
    total = 0
    for label, lang, n in dist:
        print(f"  {label:6s} {lang}: {n}")
        total += n
    print(f"  GESAMT: {total}\n")

    models = {}
    for lang in LANGS:
        lang_dist = [(label, n) for label, l, n in dist if l == lang]
        if not lang_dist:
            continue
        print(f"{'─' * 60}\nModell [{lang.upper()}]\n{'─' * 60}")
        vec, clf = _train_lang(engine, lang, lang_dist)
        if vec is not None:
            models[lang] = (vec, clf)
            evaluate(engine, vec, clf, lang)

    return models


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


def evaluate(engine, vectorizer, model, lang):
    test_query = (
        "SELECT label, content FROM samples "
        f"WHERE lang = :lang AND MOD(id, 100) < {TEST_PCT}"
    )
    df = pd.read_sql(text(test_query), engine, params={"lang": lang})
    df["y"] = df["label"].map(LABEL_MAP)
    df = df.dropna(subset=["y"])
    if df.empty:
        print(f"  ⚠ Keine Testdaten für [{lang}].")
        return

    X = vectorizer.transform(df["content"].astype(str))
    y = df["y"].astype(int).values
    y_pred = model.predict(X)
    y_proba = model.predict_proba(X)[:, 1]

    print(f"  EVALUATION [{lang.upper()}] (Hold-out {TEST_PCT}%)")
    _report(lang.upper(), y, y_pred, y_proba)

    print(f"\n  Confusion-Matrix [{lang.upper()}]  [Zeilen=wahr, Spalten=pred; 0=Mensch,1=KI]:")
    print(confusion_matrix(y, y_pred))
    print(f"\n  Classification Report [{lang.upper()}]:")
    print(classification_report(y, y_pred, labels=[0, 1],
                                target_names=["Mensch", "KI"], digits=4))


def _save_pkl(vectorizer, model, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump({"vectorizer": vectorizer, "model": model}, f)
    size = os.path.getsize(path) / (1024 * 1024)
    print(f"✓ Modell gespeichert: {path} ({size:.2f} MB)")


def save_models(models):
    for lang, (vec, clf) in models.items():
        _save_pkl(vec, clf, MODEL_PATHS[lang])


def load_models():
    models = {}
    for lang, path in MODEL_PATHS.items():
        if os.path.exists(path):
            with open(path, "rb") as f:
                data = pickle.load(f)
            models[lang] = (data["vectorizer"], data["model"])
    return models


def test_model_locally(vectorizer, model, lang=""):
    samples = {
        "de": [
            ("Mensch", "Gestern war ich mit Freunden wandern. Der Aufstieg war ziemlich steil, "
                       "aber oben hatten wir eine super Aussicht. Danach gab es noch ein Eis."),
            ("KI", "Die Implementierung dieses Systems ist grundlegend. Die Architektur dieses "
                   "Systems ist innovativ. Die Skalierbarkeit dieses Systems ist beeindruckend."),
        ],
        "en": [
            ("Mensch", "honestly i had no idea what i was doing when i started but it kinda worked "
                       "out in the end, took me like three tries though lol"),
            ("KI", "In conclusion, leveraging synergistic frameworks enables organizations to "
                   "optimize their operational efficiency across multiple domains."),
        ],
    }
    cases = samples.get(lang, [c for s in samples.values() for c in s])
    print(f"\n{'=' * 60}\nLOKALE STICHPROBEN [{lang.upper()}]\n{'=' * 60}")
    for label, txt in cases:
        X = vectorizer.transform([txt])
        p = model.predict_proba(X)[0]
        print(f"  {label:10s} -> Mensch {p[0]*100:5.1f}% | KI {p[1]*100:5.1f}%")


if __name__ == "__main__":
    try:
        print("\n" + "=" * 60)
        print("KI-TEXT-ERKENNUNG — TRAINING (Mensch vs. KI, DE+EN separat)")
        print("=" * 60)
        models = train_incremental()
        if models:
            save_models(models)
            for lang, (vec, clf) in models.items():
                test_model_locally(vec, clf, lang)
            print("\n✓ Fertig.")
    except Exception as e:
        print(f"\n✗ Fehler beim Training: {e}")
        import traceback
        traceback.print_exc()
