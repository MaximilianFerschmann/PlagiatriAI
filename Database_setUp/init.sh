#!/bin/bash
set -e

echo "========================================"
echo "PlagiatriAI — Datenbank-Initialisierung"
echo "========================================"

# Warten bis MySQL bereit ist
echo "Warte auf MySQL ($DB_HOST:$DB_PORT)..."
until mysql -h"$DB_HOST" -P"$DB_PORT" -u"$DB_USER" -p"$DB_PASSWORD" -e "SELECT 1" &>/dev/null; do
  sleep 2
done
echo "✓ MySQL erreichbar."

# Tabelle anlegen
echo "Erstelle Tabelle 'samples'..."
mysql -h"$DB_HOST" -P"$DB_PORT" -u"$DB_USER" -p"$DB_PASSWORD" "$DB_NAME" < Create_samples.sql
echo "✓ Tabelle bereit."

# Loader ausführen
run_loader() {
  echo ""
  echo "──────────────────────────────────────"
  echo "Starte: $1"
  echo "──────────────────────────────────────"
  python "$1" || echo "⚠ $1 fehlgeschlagen (wird übersprungen)"
}

run_loader load_hc3.py
run_loader load_cheat.py
run_loader load_m4_de.py
run_loader load_wikipedia_de.py

# PAN-Corpus nur laden wenn Verzeichnis gemountet wurde
if [ -d "/data/pan-plagiarism-corpus-2011" ]; then
  export PAN_DATA_DIR="/data"
  run_loader load_pan_source.py
else
  echo "⚠ PAN-Corpus nicht gefunden unter /data/ — übersprungen"
fi

# Claude-Generierung nur wenn API-Key gesetzt
if [ -n "$ANTHROPIC_API_KEY" ]; then
  run_loader generate_de_ai.py
else
  echo "⚠ ANTHROPIC_API_KEY nicht gesetzt — generate_de_ai.py übersprungen"
fi

# Vorhandene Datei laden
if [ -f "generated_de.txt" ]; then
  run_loader load_generated_file.py
fi

# Verteilung anzeigen
echo ""
echo "========================================"
echo "Datenverteilung:"
echo "========================================"
python db.py

echo ""
echo "✓ Datenbank-Initialisierung abgeschlossen."
echo "  Jetzt Modelle trainieren mit:"
echo "  docker compose exec backend python model.py"
