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
      console.log(data);
      showResults(data);
    } catch (e) {
      err.textContent = 'Fehler beim Verbinden mit dem Backend: ' + e.message;
      err.classList.add('show');
    }
  });
}

function showResults(data) {
  if (data.error) {
    console.log(data.error);
  }
}
