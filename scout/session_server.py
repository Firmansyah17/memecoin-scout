"""Server lokal kecil untuk menyimpan sesi GMGN dalam 1 klik (tanpa copy-paste).

Jalankan lewat `python -m scout --supervise` (otomatis ikut start), lalu buka
http://localhost:8787 di browser yang sama dengan tempat kamu login gmgn.ai.
Halaman akan mencari token (JWT eyJ...) di localStorage GMGN dan mengirimnya
ke server ini untuk disimpan ke gmgn_session.json.

Hanya bind ke 127.0.0.1 — tidak bisa diakses dari jaringan luar.
"""
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}")

PAGE = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GMGN Session Keeper</title><style>
:root{--bg:#0b0f1a;--card:#121a2b;--line:#1e2a44;--txt:#e6edf7;--mut:#8ea0c0;--ok:#22c55e;--warn:#f59e0b;--bad:#ef4444}
*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#0b0f1a,#0e1526 60%,#0b1220);color:var(--txt);
font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Arial;padding:32px 18px}
.wrap{max-width:640px;margin:0 auto}
h1{font-size:22px;margin-bottom:6px}.sub{color:var(--mut);font-size:13px;line-height:1.6}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;margin-top:16px}
button{background:#2563eb;color:#fff;border:0;border-radius:10px;padding:12px 18px;font-size:15px;
font-weight:700;cursor:pointer;width:100%}button:hover{background:#1d4ed8}
button:disabled{background:#334155;cursor:not-allowed}
textarea{width:100%;min-height:90px;background:#0a1220;color:var(--txt);border:1px solid var(--line);
border-radius:10px;padding:10px;font-family:ui-monospace,monospace;font-size:11px}
.st{font-size:13px;margin-top:12px;line-height:1.6}
.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}
.steps{font-size:13px;color:#c7d3e8;line-height:1.9;margin-top:10px}
.steps b{color:#fff}
.big{font-size:44px;text-align:center;margin:10px 0}
code{background:#0a1220;border:1px solid var(--line);border-radius:6px;padding:1px 6px;font-size:12px}
.foot{color:#5f7192;font-size:11.5px;margin-top:18px;line-height:1.6}
.auto{display:none}
</style></head><body><div class="wrap">
<h1>🔑 GMGN Session Keeper</h1>
<div class="sub">Simpan sesi GMGN dalam <b>1 klik</b> dari browser ini — tanpa copy-paste.</div>

<div class="card" id="c-main">
  <div class="steps">
    1. Pastikan kamu sudah <b>login/buka gmgn.ai</b> di tab browser ini.<br>
    2. Tekan tombol di bawah. Halaman akan mencari token sesi GMGN (JWT) di
       <code>localStorage</code> lalu mengirimnya ke scanner lokal.<br>
    3. Selesai — token valid ±30 menit. Ulangi kapan pun kiriman Telegram datang.
  </div>
  <div style="margin-top:16px"><button id="btn">⚡ Deteksi &amp; Simpan Otomatis</button></div>
  <div class="st" id="msg"></div>
  <div style="margin-top:14px;font-size:12px;color:var(--mut)">
    Tidak ketemu otomatis? Buka gmgn.ai → F12 → Network → refresh → klik request
    <code>/api/v1/rank/...</code> → salin header <code>Authorization</code> &amp; <code>Cookie</code>
    → tempel di sini:
  </div>
  <textarea id="manual" placeholder='Authorization: Bearer eyJ...  (atau tempel "Copy as cURL")'></textarea>
  <div style="margin-top:8px"><button id="btn2" style="background:#334155">Simpan dari tempelan</button></div>
  <div class="st" id="msg2"></div>
</div>

<div class="card auto" id="c-done">
  <div class="big">✅</div>
  <div class="st ok" style="text-align:center;font-size:15px" id="done-msg">Sesi tersimpan!</div>
  <div class="st" style="text-align:center;color:var(--mut)" id="done-exp"></div>
  <div style="margin-top:14px"><button id="btn3" style="background:#334155">Tutup tab ini</button></div>
</div>
<div class="foot">Server ini hanya berjalan di 127.0.0.1 (komputer kamu sendiri) dan hanya
mengirim data ke scanner lokal. Token tidak dikirim ke internet selain ke gmgn.ai saat scan.</div>
</div>
<script>
function findJwt(){
  const stores=[localStorage,sessionStorage];
  for(const s of stores){
    for(const k of Object.keys(s)){
      const v=s.getItem(k)||'';
      const m=v.match(/eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/);
      if(m) return m[0];
      if(v.startsWith('{')||v.startsWith('[')){
        try{const m2=JSON.stringify(JSON.parse(v)).match(/eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/);if(m2)return m2[0];}catch(e){}
      }
    }
  }
  return null;
}
async function save(auth,cookie){
  const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({authorization:auth,cookie:cookie,user_agent:navigator.userAgent})});
  return r.json();
}
function done(j){
  document.getElementById('c-main').style.display='none';
  const d=document.getElementById('c-done'); d.style.display='block';
  document.getElementById('done-msg').textContent='Sesi tersimpan! Token berlaku ± '+j.exp_min+' menit.';
  document.getElementById('done-exp').textContent='Berikutnya: buka tab ini lagi kalau scanner bilang sesi kedaluwarsa.';
}
document.getElementById('btn').onclick=async()=>{
  const msg=document.getElementById('msg');
  const tok=findJwt();
  if(!tok){msg.innerHTML='<span class="warn">Token tidak ditemukan di localStorage.</span> Pastikan tab gmgn.ai sudah dibuka &amp; login di browser ini, lalu muat ulang halaman ini. Atau pakai tempel manual di bawah.';return;}
  msg.textContent='Menyimpan…';
  try{const j=await save('Bearer '+tok,document.cookie);if(j.ok)done(j);else msg.innerHTML='<span class="bad">Gagal: '+(j.error||'?')+'</span>';}
  catch(e){msg.innerHTML='<span class="bad">Gagal menghubungi server lokal. Pastikan scanner berjalan.</span>';}
};
document.getElementById('btn2').onclick=async()=>{
  const raw=document.getElementById('manual').value.trim();
  const msg=document.getElementById('msg2');
  if(!raw){msg.textContent='Tempel dulu header-nya.';return;}
  msg.textContent='Menyimpan…';
  try{const j=await fetch('/save-raw',{method:'POST',headers:{'Content-Type':'text/plain'},body:raw}).then(r=>r.json());
    if(j.ok)done(j);else msg.innerHTML='<span class="bad">Gagal: '+(j.error||'?')+'</span>';}
  catch(e){msg.innerHTML='<span class="bad">Gagal menghubungi server lokal.</span>';}
};
document.getElementById('btn3').onclick=()=>window.close();
// status awal
fetch('/status').then(r=>r.json()).then(s=>{
  if(s.has_session){document.getElementById('msg').innerHTML=
    '<span class="ok">Sesi tersimpan '+(s.age_min==null?'-':Math.round(s.age_min)+' menit lalu')+
    (s.exp_valid?' · token masih valid':' · <span class="warn">token sudah kedaluwarsa, refresh lagi</span>')+'</span>';}
});
</script></body></html>"""


def _parse_raw(text: str) -> dict:
    """Terima tempelan header manual / 'Copy as cURL' / JSON."""
    out = {}
    m = JWT_RE.search(text)
    if m:
        out["authorization"] = "Bearer " + m.group(0)
    cm = re.search(r"(?:-H\s*['\"]cookie:\s*|^cookie:\s*)([^\n'\"]+)", text, re.I | re.M)
    if cm:
        out["cookie"] = cm.group(1).strip()
    um = re.search(r"user-agent:\s*([^\n'\"]+)", text, re.I)
    if um:
        out["user_agent"] = um.group(1).strip()
    return out


class _Handler(BaseHTTPRequestHandler):
    server_version = "GMGNSessionKeeper/1.0"

    # --- helpers
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _page(self):
        body = PAGE.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # senyap
        pass

    # --- routes
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._page()
        if self.path == "/status":
            return self._json(200, self.server.status())
        self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(n, 200_000)).decode("utf-8", "replace")
            if self.path == "/save":
                data = json.loads(raw or "{}")
                auth = str(data.get("authorization") or "")
                cookie = str(data.get("cookie") or "")
                ua = str(data.get("user_agent") or "")
                payload = {}
                if JWT_RE.search(auth):
                    payload["authorization"] = ("Bearer " + JWT_RE.search(auth).group(0))
                if cookie:
                    payload["cookie"] = cookie
                if ua:
                    payload["user_agent"] = ua
                return self._save(payload)
            if self.path == "/save-raw":
                return self._save(_parse_raw(raw))
            self._json(404, {"ok": False, "error": "not found"})
        except Exception as e:  # noqa: BLE001
            self._json(500, {"ok": False, "error": str(e)})

    def _save(self, payload: dict):
        from .gmgn import jwt_expiry  # lokal, hindari import melingkar
        if not payload.get("authorization"):
            return self._json(400, {"ok": False, "error": "authorization (JWT eyJ...) tidak ditemukan"})
        path = self.server.session_file
        old = {}
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    old = json.load(f)
            except Exception:  # noqa: BLE001
                old = {}
        # cookie/UA lama dipertahankan bila request baru tidak membawa
        merged = {**old, **payload}
        merged["_saved_at"] = int(time.time())
        with open(path, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2)
        exp = jwt_expiry(merged["authorization"])
        print(f"[session-keeper] sesi GMGN disimpan (valid ±{exp.get('left_min')} menit)", flush=True)
        self._json(200, {"ok": True, "exp_min": exp.get("left_min", 0)})


class SessionServer:
    def __init__(self, session_file: str = "gmgn_session.json", port: int = 8787):
        self.session_file = session_file
        self.port = port
        self.httpd = None

    def status(self) -> dict:
        import os
        if not os.path.exists(self.session_file):
            return {"has_session": False, "age_min": None, "exp_valid": False}
        try:
            with open(self.session_file, encoding="utf-8") as f:
                data = json.load(f)
            from .gmgn import jwt_expiry
            exp = jwt_expiry(data.get("authorization", ""))
            return {"has_session": True,
                    "age_min": round((time.time() - os.path.getmtime(self.session_file)) / 60, 1),
                    "exp_valid": exp.get("valid", False),
                    "exp_left_min": exp.get("left_min", 0)}
        except Exception:  # noqa: BLE001
            return {"has_session": False, "age_min": None, "exp_valid": False}

    def start(self) -> "SessionServer":
        httpd = ThreadingHTTPServer(("127.0.0.1", self.port), _Handler)
        httpd.session_file = self.session_file
        httpd.status = self.status
        self.httpd = httpd
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return self

    def url(self) -> str:
        return f"http://localhost:{self.port}/"
