# PlagiatriAI
**Ein KI-basierter Plagiats- und Text-Authentizitäts-Checker für Web-Nutzung.** Erkennt sowohl Plagiate aus Quellen als auch KI-generierte Texte. Perfekt für Schulprojekte, Lehrer und Studenten.

## 🎯 Projektbeschreibung
PlagiatriAI ist eine webbasierte Anwendung, die Texte auf Plagiate (Kopien/Paraphrasen) und KI-generierten Inhalt prüft. Basierend auf TF-IDF, Cosine-Similarity und optionalen KI-Embeddings vergleicht es hochgeladene Dokumente mit lokalen Datensätzen wie PAN-PC-11 (originale + plagiatierte Texte von Menschen). Zusätzlich erkennt es AI-Textmuster via Perplexity-Scores.

**Kernfeatures:**
- Plagiatsvergleich mit PAN-PC-11 Corpus (Source + Suspicious Documents)
- KI-Text-Detektion (Burstiness, Embedding-Klassifikation)
- Web-Upload und interaktiver Report mit Similarity-Scores
- Streamlit-basierte UI für einfache Bedienung

## 🛠️ Technische Umsetzung
### Backend (Python)


**Datenquelle:** PAN Plagiarism Corpus 2011 – 50% originale Menschentexte + 25% plagiatierte Fälle[web:21]

### Frontend
- Drag-and-Drop Upload (.txt, .docx)
- Heatmap-Visualisierung von Plagiat-Passagen

## 🚀 Installation & Start
1. **Abhängigkeiten installieren:**
   ```bash
   pip install streamlit scikit-learn nltk pandas beautifulsoup4 faiss-cpu
