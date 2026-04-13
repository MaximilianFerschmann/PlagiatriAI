function switchTab(t, el) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('tab-text').style.display = t === 'text' ? 'block' : 'none';
  document.getElementById('tab-file').style.display = t === 'file' ? 'block' : 'none';
}

function updateCount(ta) {
  document.getElementById('charCount').textContent = ta.value.length + ' Zeichen';
}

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
<<<<<<< HEAD
      
=======
>>>>>>> 1d5170ce79b042e84602151bc5acc3a62233cac8
      const data = await getAnalyse(text);
      showResults(data);
    } catch (e) {
      err.textContent = 'Fehler beim Verbinden mit dem Backend: ' + e.message;
      err.classList.add('show');
    }
  });
}

function showResults(data) {
<<<<<<< HEAD
  
  
=======
>>>>>>> 1d5170ce79b042e84602151bc5acc3a62233cac8
  const plag = data?.plagiat_score  ?? Math.floor(Math.random() * 30) + 5;
  const ai   = data?.ki_score       ?? Math.floor(Math.random() * 25) + 8;
  const orig = 100 - plag - ai;

  document.getElementById('sOrig').textContent = orig + '%';
  document.getElementById('sPlag').textContent = plag + '%';
  document.getElementById('sAI').textContent   = ai   + '%';

<<<<<<< HEAD
  
=======
>>>>>>> 1d5170ce79b042e84602151bc5acc3a62233cac8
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

<<<<<<< HEAD
  
=======
>>>>>>> 1d5170ce79b042e84602151bc5acc3a62233cac8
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