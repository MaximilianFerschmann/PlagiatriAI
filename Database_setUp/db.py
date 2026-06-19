"""
Gemeinsamer DB-Zugriff für die Daten-Loader.

Schreibt in die `samples`-Tabelle (Mensch-vs-KI-Trainingsdaten).
Verbindung standardmäßig zum lokal gemappten MySQL-Container (Port 3306),
per Env-Variablen überschreibbar.
"""
import os
import mysql.connector

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "MyPass123!")
DB_NAME = os.getenv("DB_NAME", "plagiatriai")

_INSERT = "INSERT INTO samples (label, lang, dataset, content) VALUES (%s, %s, %s, %s)"


def get_conn():
    return mysql.connector.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER,
        password=DB_PASSWORD, database=DB_NAME,
    )


class SampleWriter:
    """
    Batch-Writer mit Cap pro (label, lang). Verwendung:

        with SampleWriter("hc3") as w:
            for ...:
                if w.add("human", "en", text): ...
    """
    def __init__(self, dataset, batch_size=1000, cap_per_cell=None):
        self.dataset = dataset
        self.batch_size = batch_size
        self.cap_per_cell = cap_per_cell  # None = unbegrenzt
        self.counts = {}
        self._buf = []
        self._conn = None
        self._cur = None

    def __enter__(self):
        self._conn = get_conn()
        self._cur = self._conn.cursor()
        return self

    def add(self, label, lang, content):
        """Fügt eine Passage hinzu. Gibt False zurück, wenn Cap erreicht."""
        key = (label, lang)
        n = self.counts.get(key, 0)
        if self.cap_per_cell is not None and n >= self.cap_per_cell:
            return False
        content = (content or "").strip()
        if not content:
            return False
        self._buf.append((label, lang, self.dataset, content))
        self.counts[key] = n + 1
        if len(self._buf) >= self.batch_size:
            self._flush()
        return True

    def cell_full(self, label, lang):
        if self.cap_per_cell is None:
            return False
        return self.counts.get((label, lang), 0) >= self.cap_per_cell

    def _flush(self):
        if self._buf:
            self._cur.executemany(_INSERT, self._buf)
            self._conn.commit()
            self._buf.clear()

    def __exit__(self, *exc):
        try:
            self._flush()
        finally:
            if self._cur:
                self._cur.close()
            if self._conn:
                self._conn.close()
        total = sum(self.counts.values())
        print(f"[{self.dataset}] geschrieben: {total} Passagen  {dict(self.counts)}")


def print_distribution():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT label, lang, COUNT(*) FROM samples GROUP BY label, lang ORDER BY label, lang")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    print("\n=== Verteilung in samples ===")
    for label, lang, n in rows:
        print(f"  {label:6s} {lang}: {n}")
    print(f"  GESAMT: {sum(r[2] for r in rows)}\n")


if __name__ == "__main__":
    print_distribution()
