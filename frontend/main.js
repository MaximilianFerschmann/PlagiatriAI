import { getAnalyse, getAnalyseFile } from './API_Client.js';

let currentTab = 'text';
let selectedFile = null;
let selectedLang = 'auto';

window.selectLang = function(btn) {
  document.querySelectorAll('.lang-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  selectedLang = btn.dataset.lang;
}

window.switchTab = function(t, el) {
  currentTab = t;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('tab-text').style.display = t === 'text' ? 'block' : 'none';
  document.getElementById('tab-file').style.display = t === 'file' ? 'block' : 'none';
}

window.updateCount = function(ta) {
  document.getElementById('charCount').textContent = ta.value.length + ' Zeichen';
}

window.dv = function(e, on) {
  e.preventDefault();
  document.getElementById('dropZone').classList.toggle('over', on);
}
window.drop = function(e) {
  e.preventDefault();
  window.dv(e, false);
  const f = e.dataTransfer.files[0];
  if (f) setFile(f);
}
window.filePicked = function(i) {
  if (i.files.length) setFile(i.files[0]);
}

function setFile(f) {
  selectedFile = f;
  document.getElementById('fileLabel').textContent = '📄 ' + f.name;
}

function runProgress(steps, onDone) {
  const fill = document.getElementById('progFill');
  const lbl  = document.getElementById('progLabel');
  let i = 0;
  const iv = setInterval(() => {
    if (i < steps.length) {
      fill.style.width = steps[i][0] + '%';
      lbl.textContent  = steps[i][1];
      i++;
    } else {
      clearInterval(iv);
      setTimeout(onDone, 300);
    }
  }, 380);
}

window.analyse = async function() {
  const text = document.getElementById('mainText').value.trim();
  const prog = document.getElementById('prog');
  const res  = document.getElementById('results');
  const err  = document.getElementById('errMsg');

  // Eingabe je nach aktivem Tab validieren
  if (currentTab === 'file') {
    if (!selectedFile) {
      alert('Bitte zuerst eine Datei auswählen.');
      return;
    }
  } else if (!text) {
    alert('Bitte zuerst Text eingeben.');
    return;
  }

  prog.classList.add('show');
  res.classList.remove('show');
  err.classList.remove('show');

  const steps = [
    [15,  currentTab === 'file' ? 'Datei wird hochgeladen...' : 'Text wird gesendet...'],
    [35,  'Tokenisierung...'],
    [55,  'Corpus-Vergleich...'],
    [75,  'KI-Muster analysieren...'],
    [90,  'Report generieren...'],
    [100, 'Fertig.']
  ];

  runProgress(steps, async () => {
    prog.classList.remove('show');
    try {
      const data = currentTab === 'file'
        ? await getAnalyseFile(selectedFile, selectedLang)
        : await getAnalyse(text, selectedLang);
      showResults(data);
    } catch (e) {
      err.textContent = 'Fehler beim Verbinden mit dem Backend: ' + e.message;
      err.classList.add('show');
    }
  });
}

function showResults(data) {
  const err = document.getElementById('errMsg');

  if (!data || data.error) {
    err.textContent = 'Analyse fehlgeschlagen: ' + (data && data.error ? data.error : 'unbekannter Fehler');
    err.classList.add('show');
    return;
  }

  const ai    = Number(data.ai_score ?? 0);
  const human = Number(data.human_score ?? (100 - ai));
  document.getElementById('sOrig').textContent = human.toFixed(1) + '%';
  document.getElementById('sAI').textContent   = ai.toFixed(1) + '%';

  const langNames = { de: 'Deutsch', en: 'English' };
  const lang = data.detected_lang || 'en';
  document.getElementById('resLang').textContent = `Modell: ${langNames[lang] || lang}`;

  // Heatmap (Backend liefert fertiges HTML mit <span class="hi/md">)
  const heat = document.getElementById('heatText');
  heat.innerHTML = data.heatmap_text || '<em>Keine Heatmap verfügbar.</em>';

  // Quellen (optional – Backend liefert aktuell keine, daher robust behandeln)
  renderSources(data.sources);

  document.getElementById('results').classList.add('show');
  document.getElementById('results').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function renderSources(sources) {
  const list = document.getElementById('srcList');

  if (!Array.isArray(sources) || sources.length === 0) {
    list.style.display = 'none';
    list.innerHTML = '';
    return;
  }

  list.style.display = '';
  list.innerHTML = sources.map(s => {
    const pct = Math.round(Number(s.score) || 0);
    const name = s.name ?? 'Unbekannte Quelle';
    return `
      <div class="src-item">
        <span class="src-name">${escapeHtml(name)}</span>
        <div class="src-bar-wrap">
          <div class="src-bar"><div class="src-bar-fill" style="width:${pct}%"></div></div>
        </div>
        <span class="src-pct">${pct}%</span>
      </div>`;
  }).join('');
}

function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}
