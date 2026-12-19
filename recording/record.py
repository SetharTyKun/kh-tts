"""Recording page for Sethar's voice dataset.

Run (from the kh-tts folder):
    python3 recording/record.py
then open http://localhost:8765 in Chrome or Safari.

- Shows one sentence from recording/script.txt (id|Khmer) at a time.
- Records raw audio from the mic (no noise suppression, no echo cancel, no auto gain),
  saves it as recording/wavs/<id>.wav (16-bit mono, the mic's own sample rate, usually 48 kHz).
- Redo keeps the old take in recording/wavs/old/.
- Flag a sentence that sounds unnatural: it goes to recording/flags.txt.
Only uses Python's standard library. Stop with Ctrl+C.
"""
import http.server, json, os, shutil, socketserver, time, urllib.parse, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "script.txt")
WAVS = os.path.join(HERE, "wavs")
OLD = os.path.join(WAVS, "old")
FLAGS = os.path.join(HERE, "flags.txt")
PORT = 8765


def load_script():
    rows = []
    for line in open(SCRIPT, encoding="utf-8"):
        if "|" in line:
            sid, text = line.rstrip("\n").split("|", 1)
            rows.append({"id": sid.strip(), "text": text.strip(),
                         "done": os.path.exists(os.path.join(WAVS, sid.strip() + ".wav"))})
    return rows


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            self.send(200, PAGE, "text/html; charset=utf-8")
        elif u.path == "/api/script":
            self.send(200, json.dumps(load_script(), ensure_ascii=False))
        elif u.path.startswith("/wav/"):
            sid = os.path.basename(u.path[5:])
            f = os.path.join(WAVS, sid + ".wav")
            if os.path.exists(f):
                self.send(200, open(f, "rb").read(), "audio/wav")
            else:
                self.send(404, "{}")
        else:
            self.send(404, "{}")

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if u.path == "/api/save":
            sid = os.path.basename(q.get("id", [""])[0])
            if not sid or not body.startswith(b"RIFF"):
                return self.send(400, '{"ok": false}')
            os.makedirs(OLD, exist_ok=True)
            f = os.path.join(WAVS, sid + ".wav")
            if os.path.exists(f):  # keep the earlier take
                shutil.move(f, os.path.join(OLD, f"{sid}_{time.strftime('%Y%m%d-%H%M%S')}.wav"))
            open(f, "wb").write(body)
            self.send(200, '{"ok": true}')
        elif u.path == "/api/flag":
            sid = os.path.basename(q.get("id", [""])[0])
            note = body.decode("utf-8", "replace").replace("\n", " ").strip()
            with open(FLAGS, "a", encoding="utf-8") as fh:
                fh.write(f"{sid}\t{note}\n")
            self.send(200, '{"ok": true}')
        else:
            self.send(404, "{}")


PAGE = r"""<!DOCTYPE html>
<html lang="km"><head><meta charset="utf-8"><title>Recording</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root { --bg:#14161a; --card:#1d2026; --line:#2c3038; --text:#eceef2; --dim:#9aa1ad; --rec:#e5484d; --ok:#46a758; --warn:#f5a524; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,"Noto Sans Khmer","Khmer OS Battambang",sans-serif; }
header { display:flex; gap:16px; align-items:center; padding:14px 22px; border-bottom:1px solid var(--line); }
header b { font-size:15px; }
#progress { color:var(--dim); font-size:14px; }
#bar { flex:1; height:6px; background:var(--line); border-radius:3px; overflow:hidden; }
#bar i { display:block; height:100%; background:var(--ok); width:0; }
select { background:var(--card); color:var(--text); border:1px solid var(--line); border-radius:6px; padding:5px 8px; max-width:260px; }
main { max-width:1000px; margin:0 auto; padding:30px 22px; }
#sid { color:var(--dim); font-size:14px; margin-bottom:10px; }
#text { font-size:40px; line-height:1.75; min-height:150px; padding:26px 30px; background:var(--card); border:1px solid var(--line); border-radius:12px; }
#meter { height:14px; background:var(--line); border-radius:7px; overflow:hidden; margin:22px 0 6px; }
#meter i { display:block; height:100%; width:0; background:var(--ok); transition:width .05s; }
#info { color:var(--dim); font-size:14px; min-height:20px; }
#info.warn { color:var(--warn); } #info.bad { color:var(--rec); }
.row { display:flex; gap:10px; flex-wrap:wrap; margin-top:18px; align-items:center; }
button { font:inherit; font-size:16px; padding:12px 20px; border-radius:9px; border:1px solid var(--line); background:var(--card); color:var(--text); cursor:pointer; }
button:disabled { opacity:.4; cursor:default; }
#rec { background:var(--rec); border-color:var(--rec); color:#fff; min-width:170px; font-weight:600; }
#rec.on { animation:pulse 1s infinite; }
@keyframes pulse { 50% { opacity:.6; } }
#keep { background:var(--ok); border-color:var(--ok); color:#fff; font-weight:600; }
kbd { font-size:12px; color:var(--dim); border:1px solid var(--line); border-radius:4px; padding:1px 5px; margin-left:6px; }
#flagbox { display:none; gap:8px; margin-top:12px; } #flagbox input { flex:1; font:inherit; padding:10px; border-radius:8px; border:1px solid var(--line); background:var(--card); color:var(--text); }
.done { color:var(--ok); }
footer { color:var(--dim); font-size:13px; margin-top:30px; line-height:1.7; }
</style></head><body>
<header><b>Recording</b><span id="progress">Loading…</span><div id="bar"><i></i></div>
<select id="mic" title="Microphone"></select></header>
<main>
  <div id="sid"></div>
  <div id="text"></div>
  <div id="meter"><i></i></div>
  <div id="info">Press Record (space), read the sentence, press Stop (space).</div>
  <div class="row">
    <button id="rec">● Record<kbd>space</kbd></button>
    <button id="play" disabled>▶ Play<kbd>P</kbd></button>
    <button id="keep" disabled>✓ Keep, next<kbd>enter</kbd></button>
    <button id="redo" disabled>↺ Redo<kbd>R</kbd></button>
  </div>
  <div class="row">
    <button id="prev">← Back</button>
    <button id="next">Next →</button>
    <button id="todo">Next not recorded</button>
    <button id="flag">⚑ Flag sentence</button>
  </div>
  <div id="flagbox" class="row"><input id="note" placeholder="What is wrong with this sentence? (optional)"><button id="sendflag">Send</button></div>
  <footer>Wait half a second before and after you speak. Same distance from the mic every time.
  Files go to recording/wavs/. A redo keeps the old take in wavs/old/.</footer>
</main>
<script>
const $ = id => document.getElementById(id);
let rows = [], i = 0, stream = null, ctx = null, src = null, proc = null;
let chunks = [], recording = false, lastWav = null, lastUrl = null, rate = 48000, saved = false;

async function loadScript() {
  rows = await (await fetch('/api/script')).json();
  const k = rows.findIndex(r => !r.done); i = k < 0 ? 0 : k; show();
}
function show() {
  const r = rows[i]; if (!r) return;
  $('sid').innerHTML = r.id + ' · ' + (i + 1) + ' / ' + rows.length + (r.done ? ' · <span class="done">recorded ✓</span>' : '');
  $('text').textContent = r.text;
  const done = rows.filter(x => x.done).length;
  $('progress').textContent = done + ' / ' + rows.length + ' recorded';
  $('bar').firstElementChild.style.width = (100 * done / rows.length) + '%';
  lastWav = null; saved = false; $('keep').disabled = true; $('redo').disabled = true;
  $('play').disabled = !r.done; $('flagbox').style.display = 'none';
  setInfo('Press Record (space), read the sentence, press Stop (space).');
}
function setInfo(t, cls) { $('info').textContent = t; $('info').className = cls || ''; }

async function listMics() {
  const devs = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'audioinput');
  const sel = $('mic'), cur = sel.value; sel.innerHTML = '';
  devs.forEach(d => { const o = document.createElement('option'); o.value = d.deviceId; o.textContent = d.label || 'Microphone'; sel.append(o); });
  if (cur) sel.value = cur;
}
async function openMic() {
  if (stream) stream.getTracks().forEach(t => t.stop());
  const id = $('mic').value;
  stream = await navigator.mediaDevices.getUserMedia({ audio: {
    deviceId: id ? { exact: id } : undefined, channelCount: 1,
    echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  if (!ctx) ctx = new AudioContext();
  rate = ctx.sampleRate;
  if (src) src.disconnect();
  src = ctx.createMediaStreamSource(stream);
  if (!proc) {
    proc = ctx.createScriptProcessor(4096, 1, 1);
    proc.onaudioprocess = e => {
      const d = e.inputBuffer.getChannelData(0);
      let peak = 0; for (let k = 0; k < d.length; k++) { const a = Math.abs(d[k]); if (a > peak) peak = a; }
      const m = $('meter').firstElementChild;
      m.style.width = Math.min(100, peak * 100) + '%';
      m.style.background = peak > 0.98 ? 'var(--rec)' : peak > 0.7 ? 'var(--warn)' : 'var(--ok)';
      if (recording) chunks.push(new Float32Array(d));
    };
    proc.connect(ctx.destination);  // the processor outputs silence; needed so it keeps running
  }
  src.connect(proc);
  await listMics();
}

function toWav(samples, sr) {
  const buf = new ArrayBuffer(44 + samples.length * 2), v = new DataView(buf);
  const w = (o, s) => { for (let k = 0; k < s.length; k++) v.setUint8(o + k, s.charCodeAt(k)); };
  w(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  w(36, 'data'); v.setUint32(40, samples.length * 2, true);
  for (let k = 0; k < samples.length; k++) {
    const s = Math.max(-1, Math.min(1, samples[k])); v.setInt16(44 + k * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: 'audio/wav' });
}
function check(samples, sr) {
  // simple checks: length, clipping, loudness, background noise in the first 0.3 s
  const dur = samples.length / sr;
  let peak = 0; for (const x of samples) { const a = Math.abs(x); if (a > peak) peak = a; }
  const head = samples.subarray(0, Math.floor(0.3 * sr));
  let e = 0; for (const x of head) e += x * x; const noiseDb = 10 * Math.log10(e / Math.max(1, head.length) + 1e-12);
  const msgs = [`${dur.toFixed(1)} s`, `peak ${(peak * 100).toFixed(0)}%`, `background ${noiseDb.toFixed(0)} dB`];
  let cls = '';
  if (peak > 0.98) { msgs.push('TOO LOUD (clipped): lower the gain, then Redo'); cls = 'bad'; }
  else if (peak < 0.15) { msgs.push('very quiet: raise the gain or move closer'); cls = 'warn'; }
  if (noiseDb > -45) { msgs.push('noisy room'); cls = cls || 'warn'; }
  if (dur < 0.8) { msgs.push('very short'); cls = cls || 'warn'; }
  return [msgs.join(' · '), cls];
}

async function toggleRec() {
  if (!recording) {
    try { if (!stream) await openMic(); await ctx.resume(); }
    catch (err) { setInfo('Could not open the microphone: ' + err.message, 'bad'); return; }
    chunks = []; recording = true; lastWav = null;
    $('rec').classList.add('on'); $('rec').firstChild.textContent = '■ Stop';
    ['play', 'keep', 'redo', 'prev', 'next', 'todo'].forEach(b => $(b).disabled = true);
    setInfo('Recording… read the sentence, then press Stop (space).');
  } else {
    recording = false;
    $('rec').classList.remove('on'); $('rec').firstChild.textContent = '● Record';
    const n = chunks.reduce((a, c) => a + c.length, 0), all = new Float32Array(n);
    let o = 0; for (const c of chunks) { all.set(c, o); o += c.length; }
    lastWav = toWav(all, rate);
    if (lastUrl) URL.revokeObjectURL(lastUrl); lastUrl = URL.createObjectURL(lastWav);
    const [msg, cls] = check(all, rate); setInfo(msg + '  — Enter to keep, R to redo.', cls);
    ['play', 'keep', 'redo', 'prev', 'next', 'todo'].forEach(b => $(b).disabled = false);
    new Audio(lastUrl).play();
  }
}
async function keep() {
  if (!lastWav) return;
  const r = rows[i];
  const res = await fetch('/api/save?id=' + encodeURIComponent(r.id), { method: 'POST', body: lastWav });
  if (!res.ok) { setInfo('Saving failed. Is record.py still running?', 'bad'); return; }
  r.done = true;
  const k = rows.findIndex((x, j) => j > i && !x.done);
  if (k >= 0) i = k; else if (i < rows.length - 1) i++;
  show();
  if (rows.every(x => x.done)) setInfo('All sentences recorded. Great work!');
}
function play() { new Audio(lastUrl && lastWav ? lastUrl : '/wav/' + rows[i].id + '?t=' + Date.now()).play(); }

$('rec').onclick = toggleRec; $('keep').onclick = keep; $('play').onclick = play;
$('redo').onclick = () => { lastWav = null; toggleRec(); };
$('prev').onclick = () => { if (i > 0) { i--; show(); } };
$('next').onclick = () => { if (i < rows.length - 1) { i++; show(); } };
$('todo').onclick = () => { const k = rows.findIndex((x, j) => j > i && !x.done); const k2 = k >= 0 ? k : rows.findIndex(x => !x.done); if (k2 >= 0) { i = k2; show(); } };
$('flag').onclick = () => { $('flagbox').style.display = 'flex'; $('note').focus(); };
$('sendflag').onclick = async () => {
  await fetch('/api/flag?id=' + encodeURIComponent(rows[i].id), { method: 'POST', body: $('note').value });
  $('note').value = ''; $('flagbox').style.display = 'none'; setInfo('Flagged. Thank you: Claude will look at it.');
};
$('mic').onchange = () => openMic().catch(err => setInfo('Could not open that microphone: ' + err.message, 'bad'));
document.addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT') { if (e.key === 'Enter') $('sendflag').click(); return; }
  if (e.code === 'Space') { e.preventDefault(); toggleRec(); }
  else if (e.key === 'Enter' && !$('keep').disabled) { e.preventDefault(); keep(); }
  else if ((e.key === 'r' || e.key === 'R') && !$('redo').disabled) $('redo').click();
  else if ((e.key === 'p' || e.key === 'P') && !$('play').disabled) play();
  else if (e.key === 'ArrowRight' && !recording) $('next').click();
  else if (e.key === 'ArrowLeft' && !recording) $('prev').click();
});
document.querySelectorAll('button').forEach(b => b.addEventListener('mouseup', () => b.blur()));
loadScript();
openMic().catch(() => setInfo('Allow the microphone when the browser asks, then press Record.', 'warn'));
</script></body></html>"""


def main():
    os.makedirs(WAVS, exist_ok=True)
    if not os.path.exists(SCRIPT):
        raise SystemExit("recording/script.txt not found")
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as srv:
        url = f"http://localhost:{PORT}"
        n = len(load_script())
        print(f"Recording page: {url}  ({n} sentences). Stop with Ctrl+C.")
        try:
            webbrowser.open(url)
        except Exception:
            pass
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
