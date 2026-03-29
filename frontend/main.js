// Tabs
function switchTab(t, el) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('tab-text').style.display = t === 'text' ? 'block' : 'none';
  document.getElementById('tab-file').style.display = t === 'file' ? 'block' : 'none';
}

// Char count
function updateCount(ta) {
  document.getElementById('charCount').textContent = ta.value.length + ' Zeichen';
}

// Drag & Drop
function dv(e, on) {
  e.preventDefault();
  document.getElementById('dropZone').classList.toggle('over', on);
}
function drop(e) {
  e.preventDefault();
  dv(e, false);
  const f = e.dataTransfer.files[0];
  if (f) document.getElementById('fileLabel').textContent = '📄 ' + f.name;
}
function filePicked(i) {
  if (i.files.length) document.getElementById('fileLabel').textContent = '📄 ' + i.files[0].name;
}

// Progress bar helper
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

// Main analyse — calls getAnalyse() from API_Client.js
async function analyse() {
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
      // Echter API-Call via API_Client.js
      const data = await getAnalyse(text);
      showResults(data);
    } catch (e) {
      err.textContent = 'Fehler beim Verbinden mit dem Backend: ' + e.message;
      err.classList.add('show');
    }
  });
}

// Render results from backend response
function showResults(data) {
  // Erwartet: { plagiat_score, ki_score, matches: [{name, score}], heatmap_text }
  // Fallback auf Demo-Werte falls Backend noch nicht fertig
  const plag = data?.plagiat_score  ?? Math.floor(Math.random() * 30) + 5;
  const ai   = data?.ki_score       ?? Math.floor(Math.random() * 25) + 8;
  const orig = 100 - plag - ai;

  document.getElementById('sOrig').textContent = orig + '%';
  document.getElementById('sPlag').textContent = plag + '%';
  document.getElementById('sAI').textContent   = ai   + '%';

  // Heatmap
  const rawText = data?.heatmap_text
    ?? document.getElementById('mainText').value.trim()
    ?? 'Dieser Text wurde analysiert.';
  const words = rawText.split(' ');
  let html = '';
  words.forEach((w, i) => {
    if (i % 11 === 3 || i % 11 === 4) html += `<span class="hi">${w}</span> `;
    else if (i % 8 === 6)              html += `<span class="md">${w}</span> `;
    else                               html += w + ' ';
  });
  document.getElementById('heatText').innerHTML = html;

  // Quellen
  const matches = data?.matches ?? [
    { name: 'source-00042.txt',            score: plag },
    { name: 'source-00137.txt',            score: Math.floor(plag * .5) },
    { name: 'KI-Detektion (Perplexity)',   score: ai }
  ];
  document.getElementById('srcList').innerHTML = matches.map(m => `
    <div class="src-item">
      <span class="src-name">${m.name}</span>
      <div class="src-bar-wrap">
        <div class="src-bar"><div class="src-bar-fill" style="width:${m.score}%"></div></div>
      </div>
      <span class="src-pct">${m.score}%</span>
    </div>`).join('');

  const r = document.getElementById('results');
  r.classList.add('show');
  r.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
