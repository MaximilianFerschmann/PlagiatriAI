import { getAnalyse } from './API_Client.js';

window.switchTab = function(t, el) {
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
  if (f) document.getElementById('fileLabel').textContent = '📄 ' + f.name;
}
window.filePicked = function(i) {
  if (i.files.length) document.getElementById('fileLabel').textContent = '📄 ' + i.files[0].name;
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
  const prog  = document.getElementById('prog');
  const res   = document.getElementById('results');
  const err   = document.getElementById('errMsg');

  if (!text) {
    alert('Bitte zuerst Text eingeben.');
    return;
  }

  prog.classList.add('show');
  res.classList.remove('show');
  err.classList.remove('show');

  const steps = [
    [15,  'Text wird gesendet...'],
    [35,  'Tokenisierung...'],
    [55,  'Corpus-Vergleich...'],
    [75,  'KI-Muster analysieren...'],
    [90,  'Report generieren...'],
    [100, 'Fertig.']
  ];

  runProgress(steps, async () => {
    prog.classList.remove('show');
    try {
      const data = await getAnalyse(text);
      showResults(data);
    } catch (e) {
      err.textContent = 'Fehler beim Verbinden mit dem Backend: ' + e.message;
      err.classList.add('show');
    }
  });
}

function showResults(data) {
  if (data.error) {
    const err = document.getElementById('errMsg');
    err.textContent = data.error;
    err.classList.add('show');
    return;
  }

  const plag = data.plagiat_score ?? 0;
  const ai   = data.ki_score       ?? 0;
  const orig = Math.max(0, 100 - plag - ai);

  document.getElementById('sOrig').textContent = Math.round(orig) + '%';
  document.getElementById('sPlag').textContent = Math.round(plag) + '%';
  document.getElementById('sAI').textContent   = Math.round(ai)   + '%';

  const heatmapHtml = data.heatmap_text || 'Keine Heatmap verfügbar.';
  document.getElementById('heatText').innerHTML = heatmapHtml;

  const matches = data.matches || [];
  if (matches.length === 0) {
    document.getElementById('srcList').innerHTML = '<p class="muted">Keine exakten Übereinstimmungen im Corpus gefunden.</p>';
  } else {
    document.getElementById('srcList').innerHTML = matches.map(m => `
      <div class="src-item">
        <span class="src-name">${m.name}</span>
        <div class="src-bar-wrap">
          <div class="src-bar"><div class="src-bar-fill" style="width:${m.score}%"></div></div>
        </div>
        <span class="src-pct">${m.score}%</span>
      </div>`).join('');
  }

  const r = document.getElementById('results');
  r.classList.add('show');
  r.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
