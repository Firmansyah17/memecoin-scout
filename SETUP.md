# 📦 PANDUAN SETUP LENGKAP — Memecoin Scout

Panduan dari nol sampai scanner jalan otomatis + laporan masuk Telegram.
Pilih jalurmu: **A) Laptop**, **B) VPS (Linux)**, atau **C) GitHub Actions (tanpa server)**.
Bisa juga dikombinasikan.

---

## 0. Yang perlu disiapkan

| Kebutuhan | Catatan |
|---|---|
| **Python 3.10+** | cek: `python3 --version` |
| **Git** | cek: `git --version` |
| **Bot Telegram** | 2 menit, gratis — langkah di bawah |
| **Browser** (Chrome/Edge/Firefox) | untuk ambil sesi GMGN 1-klik |
| Akun GitHub (untuk clone repo private) | sudah punya: `Firmansyah17` |

---

## 1. Clone repo

Repo bersifat **private**, jadi butuh autentikasi.

### Cara A — dengan Personal Access Token (paling mudah)
1. Buat token: GitHub → **Settings → Developer settings → Personal access tokens → Fine-grained tokens**
2. Repository access: **Only select repositories** → `memecoin-scout`
3. Permissions → **Contents: Read-only** (cukup untuk clone)
4. Clone:
```bash
git clone https://github.com/Firmansyah17/memecoin-scout.git
cd memecoin-scout
# saat diminta Username: isi Firmansyah17
# saat diminta Password: tempel PAT-nya (bukan password GitHub)
```

### Cara B — dengan SSH key (sekali setup, tanpa token)
```bash
ssh-keygen -t ed25519 -C "laptop"        # enter-enter saja
cat ~/.ssh/id_ed25519.pub                 # copy isinya
# GitHub → Settings → SSH and GPG keys → New SSH key → paste → save
git clone git@github.com:Firmansyah17/memecoin-scout.git
```

---

## 2. Install dependency

```bash
cd memecoin-scout

# (disarankan di VPS) buat virtualenv dulu
python3 -m venv .venv
source .venv/bin/activate                  # Windows: .venv\Scripts\activate

pip install -r requirements.txt
python3 -m scout --help                    # tes: harus keluar daftar opsi
```

> Kalau `python3 -m scout --help` error "No module named scout", pastikan kamu
> berada **di dalam folder repo** (ada folder `scout/` di situ).

---

## 3. Buat bot Telegram (sekali, 2 menit)

1. Buka Telegram → chat **@BotFather** → ketik `/newbot`
2. Ikuti instruksi → dapat **token** seperti `123456789:AAF...`
3. **Kirim 1 pesan apa saja** ke bot barumu (penting! tanpa ini bot tidak bisa kirim ke kamu)
4. Ambil **chat ID**:
   - Buka di browser: `https://api.telegram.org/bot<TOKEN>/getUpdates`
   - Cari `"chat":{"id":123456789,...}` → angka itu chat ID kamu
   - (Grup: ID diawali `-100`, dan bot harus jadi admin grup)

---

## 4. Buat file `.env`

```bash
cp .env.example .env
nano .env        # atau pakai editor apa saja
```

Isi minimal (wajib):
```ini
TG_BOT_TOKEN=123456789:AAF...     # token dari BotFather
TG_CHAT_ID=123456789              # chat id kamu
```

Kriteria bisa diubah kapan saja tanpa edit kode, contoh:
```ini
SCOUT_MAX_MCAP=10000        # mcap maksimum USD
SCOUT_DD_MIN=70             # dump minimum % dari ATH
SCOUT_DD_MAX=90             # dump maksimum % dari ATH
SCOUT_MIN_AGE_H=2           # umur minimal jam
SCOUT_MIN_LIQ=1500          # likuiditas minimal USD
SCOUT_MIN_VOL24=500         # volume 24 jam minimal USD
SCOUT_REQUIRE_X=1           # wajib ada akun X (0/1)
SCOUT_ALERT_SCORE=60        # kirim TG hanya kalau skor >= ini
```

> `.env` **tidak akan ikut ter-commit** (sudah masuk `.gitignore`). Jangan pernah
> menyalin isinya ke chat/grup.

---

## 5. Sesi GMGN (opsional tapi disarankan)

Tanpa sesi GMGN, scanner tetap jalan pakai **mode publik** (GeckoTerminal +
DexScreener). Dengan sesi, kamu dapat metrik GMGN asli: holder, smart money,
CTO, holder top-10, bundler, dan status **belum bonding**.

### 5.1 Cara 1-klik (paling gampang)
Jalankan supervisor (lihat langkah 6), lalu:
1. Buka browser, buka **gmgn.ai** (login kalau biasanya login)
2. Buka tab baru ke **http://localhost:8787**
3. Tekan tombol **⚡ Deteksi & Simpan Otomatis** → selesai (±10 detik)
4. Kalau token kedaluwarsa, bot Telegram akan kirim pesan dengan tombol
   **⚡ Refresh Sesi Sekarang** → ketuk → tekan tombol tadi lagi

> Kalau "token tidak ditemukan": di browser yang sama buka DevTools (F12) → Network,
> refresh gmgn.ai, cek apakah ada request `gmgn.ai/api/v1/...`. Atau pakai tempel
> manual: F12 → Network → klik request → copy header `Authorization` + `Cookie` →
> tempel di kotak bawah halaman 1-klik (mendukung "Copy as cURL").

### 5.2 Cara manual (di VPS / tanpa browser terbuka)
Jalankan di browser **laptop** kamu (tidak harus di VPS):
1. Buka gmgn.ai → F12 → **Network** → refresh
2. Klik request apa saja ke `/api/v1/rank/...` atau `/api/v1/...`
3. Klik kanan → **Copy as cURL**
4. Buka `http://localhost:8787` (atau lewat SSH tunnel, lihat 6.2) → tempel di kotak
   **"Simpan dari tempelan"** → tekan tombolnya
   (atau lewat Telegram: kirim ke saya untuk dipasang)

Token GMGN umurnya **±30 menit**. Sudah normal — bukan error.

---

## 6. Menjalankan scanner

### 6.1 Laptop (interaktif)

```bash
# scan sekali
python3 -m scout --out reports

# scan khusus token BELUM BONDING saja
python3 -m scout --require-unbonded

# cek status sesi GMGN
python3 -m scout --gmgn-check

# supervisor: scan tiap 30 menit + halaman sesi 1-klik + ping Telegram
python3 -m scout --supervise --interval 30
```

Hasil ada di `reports/` (`.md` dan `.json`). Buka `report.html` di browser untuk
tampilan rapi.

### 6.2 VPS (jalan terus, bisa ditinggal)

**Setup sekali:**
```bash
sudo apt update && sudo apt install -y python3 python3-venv git nano
git clone https://github.com/Firmansyah17/memecoin-scout.git ~/memecoin-scout
cd ~/memecoin-scout
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env && nano .env      # isi TG_BOT_TOKEN & TG_CHAT_ID
```

**Opsi 1: systemd (paling stabil, auto-restart kalau crash / VPS reboot)**

Buat file `/etc/systemd/system/memecoin-scout.service`:
```ini
[Unit]
Description=Memecoin Scout supervisor
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=USER_VPS_KAMU
WorkingDirectory=/home/USER_VPS_KAMU/memecoin-scout
ExecStart=/home/USER_VPS_KAMU/memecoin-scout/.venv/bin/python -m scout --supervise --interval 30
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
```

Aktifkan:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now memecoin-scout
sudo systemctl status memecoin-scout      # cek jalan
journalctl -u memecoin-scout -f           # lihat log realtime
```

**Opsi 2: tmux (tanpa systemd)**
```bash
tmux new -s scout
source .venv/bin/activate
python3 -m scout --supervise --interval 30
# detach: Ctrl+B lalu D   | masuk lagi: tmux attach -t scout
```

**Opsi 3: cron (scan saja, tanpa supervisor)**
```bash
crontab -e
# tambah baris:
0 */2 * * * cd /home/USER/memecoin-scout && .venv/bin/python -m scout --out reports >> scout.log 2>&1
```

**Akses halaman 1-klik di VPS (SSH tunnel)** — server hanya bind ke localhost VPS:
```bash
# di laptop:
ssh -L 8787:localhost:8787 USER@IP_VPS
# lalu buka http://localhost:8787 di browser laptop (yang sudah login gmgn.ai)
```

> ⚠️ Jangan buka port 8787 ke publik. Token sesi GMGN cukup sensitif.

---

## 7. Opsi tanpa server: GitHub Actions

Kalau tidak mau laptop/VPS nyala terus:
1. Repo → **Settings → Secrets and variables → Actions**
2. Tambah secret: `TG_BOT_TOKEN`, `TG_CHAT_ID`
   (opsional: `GMGN_AUTH`, `GMGN_COOKIE`, `GMGN_UA`)
3. Tab **Actions → memecoin-scout → Run workflow** untuk tes
4. Selanjutnya jalan otomatis **tiap 2 jam**; report jadi artifact 30 hari

Karena token GMGN cuma 30 menit, run terjadwal umumnya memakai mode publik.
Kalau lagi sempat, perbarui secret `GMGN_AUTH` + `GMGN_COOKIE` dan jalankan manual.

---

## 8. Update kode terbaru

```bash
cd ~/memecoin-scout
git pull
# kalau ada dependensi baru:
pip install -r requirements.txt
# restart service kalau pakai systemd:
sudo systemctl restart memecoin-scout
```

---

## 9. Troubleshooting

| Gejala | Penyebab & solusi |
|---|---|
| `fatal: Authentication failed` saat clone | PAT salah/kedaluwarsa. Buat baru (Contents: Read) atau pakai SSH |
| `No module named scout` | Salah folder. `cd` ke folder repo dulu |
| TG alert tidak masuk | `TG_CHAT_ID` salah / belum kirim pesan ke bot. Tes: `curl "https://api.telegram.org/bot<TOKEN>/sendMessage?chat_id=<ID>&text=tes"` |
| Bot error 400 "chat not found" | Kirim pesan ke bot dulu, atau ID grup salah |
| `token GMGN sudah kedaluwarsa` | Normal (30 menit). Refresh lewat halaman 1-klik. Selama itu scanner pakai mode publik |
| `board GMGN kosong — fallback` | Cookie `__cf_bm` basi. Ambil sesi baru (langkah 5) |
| Scan lambat 5–10 menit | Mode publik + rate limit GeckoTerminal (~30 req/menit). Normal. Mode GMGN hanya ~11 detik |
| `Permission denied` saat pip install di VPS | Pakai virtualenv (langkah 2) atau `pip install --user` |
| Hasil kosong terus | Window 70–90% itu sempit. Coba `--dd-max 95` atau `--max-mcap 25000` |
| Bot mengirim "4096 characters" | Terlalu banyak temuan; kecilkan `--top` atau naikkan `SCOUT_ALERT_SCORE` |

---

## 10. Keamanan — wajib dibaca

- **`.env` dan `gmgn_session.json` JANGAN pernah di-commit / di-share.** Sudah
  di-`.gitignore`, tapi tetap hati-hati saat copy-paste log.
- Sesi GMGN = sesi login akunmu. Kalau merasa bocor: **logout gmgn.ai** di browser.
- PAT GitHub: beri scope seminimal mungkin dan **revoke** setelah selesai dipakai.
- Halaman 1-klik hanya untuk `localhost`. Di VPS pakai SSH tunnel.
- **Bukan nasihat keuangan.** Token mcap <$10K sangat mudah rug/di-dump.

---

## Ringkasan alur harian

```
Pagi  : buka tab localhost:8787 → tombol Deteksi (10 detik) [kalau dapat ping dari bot]
Sepanjang hari: bot kirim temuan baru ke Telegram tiap scan (default tiap 30 menit)
Sore  : baca report di reports/ atau report.html
Kapan pun: python3 -m scout --require-unbonded   (kalau mau fokus token belum bonding)
```
