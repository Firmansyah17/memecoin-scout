# 🐸 Memecoin Scout — "runner hunter" ala GMGN → laporan + alert Telegram

Scanner otomatis yang menyisir token Solana (fokus pump.fun / microcap), menyaring
sesuai **kriteria kamu**, menganalisis chart, lalu **mengirim laporan + alert per temuan ke Telegram**.

---

## Kriteria default (sesuai permintaan)

| Filter | Default | Catatan |
|---|---|---|
| Dump dari ATH | **70–90%** | dihitung dari candle di GeckoTerminal |
| Market cap | **≤ $10.000** | dari DexScreener (fallback FDV) |
| Umur token | 4 jam – 30 hari | cepat basi di bawah 4 jam |
| Belum bonding | label + `--require-unbonded` | dari `launchpad_status=0` (GMGN) |
| Likuiditas | ≥ $1.500 | makin kecil makin gampang di-dump |
| Volume 24h | ≥ $500 | anti "pasar mati" |
| Komunitas | akun X (+TG/Web nilai tambah) | X ber-link `/status/` ditandai "bukan akun resmi" |
| Chart | pola **akumulasi** atau **pump&dump klasik** | skor struktural 0–100 |
| Narasi | dari nama/simbol/deskripsi (animal, AI, lore, CTO, dll.) | label + bonus "lore komunitas" |
| Keamanan | mint & freeze authority revoke (cek on-chain RPC) | bukan jaminan bebas rug |

Filter bisa dilonggarkan/diperketat lewat CLI atau `.env` (lihat bawah).

---

> 📖 **Baru pertama kali? Ikuti panduan langkah-demi-langkah di [SETUP.md](SETUP.md)** (clone → Telegram → .env → sesi GMGN → systemd/VPS → troubleshooting).

## Cara pakai

```bash
cd memecoin-scout
pip install -r requirements.txt

# 1) scan sekali (laporan masuk folder ./reports)
python -m scout --out reports

# 2) mode daemon: scan tiap 2 jam, auto-kirim TG tiap temuan yang skornya ≥ 60
python -m scout --serve --interval 120
```

### Contoh opsi CLI

```bash
python -m scout --max-mcap 25000 --dd-min 60 --dd-max 92   # window lebih lebar
python -m scout --require-x --min-vol24 2000                # lebih ketat
python -m scout --top 20 --gt-budget 28                     # deep-dive lebih banyak
python -m scout --no-tg                                     # laporan saja
```

> **Catatan rate limit:** API publik GeckoTerminal dibatasi ~30 req/menit, jadi
> tiap scan butuh ±2–6 menit (tergantung `--gt-budget`). Ini normal.

---

## Setup Telegram (sekali saja, 2 menit)

1. Di Telegram, chat **@BotFather** → `/newbot` → ikuti langkahnya → dapat **token**.
2. Kirim pesan apa saja ke bot barumu.
3. Buka `https://api.telegram.org/bot<TOKEN>/getUpdates` di browser → cari
   `"chat":{"id":123456789}` → itu **chat_id** kamu (grup: `-100xxxxxxxxxx`).
4. Isi di file **`.env`** (salin dari `.env.example`):

```ini
TG_BOT_TOKEN=123456:ABC-DEF...
TG_CHAT_ID=123456789
```

Alert dikirim **per token temuan** (bukan spam daftar), berisi skor, mcap, dump %,
likuiditas, pola chart, narasi, link GitHub/GMGN/DexScreener/X, dan mint address.

---

## Soal GMGN (sudah terintegrasi asli ✅)

GMGN dijaga Cloudflare → bot murni ditolak. Solusinya: **sesi browser kamu**.
Isi `.env` (atau `gmgn_session.json`):

```ini
GMGN_AUTH=Bearer eyJ...     # Request Headers: Authorization
GMGN_COOKIE=__cf_bm=...     # Request Headers: Cookie
GMGN_UA=Mozilla/5.0 ...     # User-Agent browser kamu
```

Ambil caranya: buka gmgn.ai → F12 → Network → refresh → klik request
`/api/v1/rank/...` → copy `Authorization` + `Cookie` dari Request Headers.
Token berlaku **~30 menit**; tinggal ganti kalau habis (`python -m scout --gmgn-check`
untuk cek sisa umur). Kalau sesi ada, scanner otomatis pakai **mode GMGN**
(jauh lebih cepat, 11 detik) dan kalau tidak, fallback ke mode publik
(GeckoTerminal + DexScreener, ~5 menit).

Endpoint yang dipakai: `/api/v1/rank/sol/swaps/{5m,1h,6h,24h}` (board runner,
filter `max_marketcap` server-side), `/api/v1/token_stat/sol/{mint}`,
`/api/v1/token_dev_info/sol/{mint}`, `/defi/quotation/v1/tokens/security/sol/{mint}`.

**Field GMGN yang dipakai untuk skor:**
`history_highest_market_cap` (ATH → dump%), `launchpad_status` (0 = belum bonding),
`holder_count`, `visiting_count` (komunitas aktif), `smart_degen_count`,
`cto_flag`, `creator_token_status=creator_close`, `renounced_mint/freeze`,
`top_10_holder_rate`, `bundler_rate`, `rug_ratio`, `is_honeypot`,
`twitter_username` + `twitter_dup` + `twitter_del_post_token_count`.

---

## Rumus skor (0–100)

| Komponen | Bobot maks |
|---|---|
| Akun X ada (link tweet ≠ akun resmi) | 12 |
| TG / website ada | 4 + 3 |
| Turnover volume/liq (pasar hidup) | 13 (minus 15 kalau < 0.15× = mati) |
| Likuiditas & volume 24h | 6 + 4 |
| Mint & freeze authority revoke | 15 |
| Dump pas di window ATH | 15 |
| Struktur akumulasi / pump&dump | 25 |
| Narasi (tag + lore + red-flag scam) | 11 |
| Momentum 3 hari / bonus bonding, sosial lengkap, umur | ±10 |

Badge: 🟢 ≥70 layak pantau · 🟡 55–69 · 🟠 <55. Alert TG otomatis kalau `≥ 60`.

**Pola chart:**
- **Akumulasi** = volume pasca-ATH mengering (≤0.5×), range sempit, higher-low, harga tak jauh di bawah ATH.
- **Pump & dump klasik** = run-up besar → ambruk ≥70% → volume mati, lower-highs.

---

## Struktur project

```
memecoin-scout/
├── scout/
│   ├── cli.py        # entry point, funnel scan
│   ├── sources.py    # harvest GMGN/GeckoTerminal/DexScreener, OHLCV, cek authority
│   ├── analyzer.py   # hitung dump-ATH, akumulasi vs pump&dump
│   ├── scorer.py     # skor akhir + inferensi narasi
│   ├── report.py     # laporan markdown + JSON
│   ├── telegram.py   # alert per temuan
│   ├── http.py       # rate-limit + retry
│   └── config.py     # env/CLI config
├── demo_report.html  # contoh tampilan laporan + alert TL (data demo)
├── .env.example
└── requirements.txt
```

---

## Batasan & kejujuran ⚠️

- **DYOR. Ini bukan nasihat keuangan.** Token mcap <$10K = risiko ekstrem:
  likuiditas tipis, bisa di-dump developer kapan saja, bahkan "akun X ada" pun
  bisa akun palsu. Skor tinggi **bukan** jaminan profit.
- **"Belum bonding" sekarang bisa difilter** (`--require-unbonded`) karena status
  diambil dari GMGN `launchpad_status` per token — termasuk token yang sudah
  migrasi ke `pump_amm` (sudah bonding).
- Sesi GMGN = sesi login akun kamu; **jangan share tokennya ke publik**, dan
  logout GMGN kalau ingin mematikan semua sesi.
- Data deskripsi/narasi diambil dari metadata DexScreener; narasi "bagus" tetap
  butuh mata manusia. Antisipasi: jalankan setiap 2 jam, baca laporan 2 menit,
  cek X/tg komunitasnya sebelum masuk.
- Cek tambahan sebelum beli: holder distribution & top holders, dev wallet sells,
  apakah LP di-burn/locked (lihat di GMGN/BubbleMaps/Solscan via link di laporan).

## Tanpa gonta-ganti token: supervisor 1-klik 🔑

Capek copy-paste `Authorization`/`Cookie` itu memang desain Cloudflare GMGN
(cookie `__cf_bm` cuma hidup ~30 menit). Solusinya:

```bash
python -m scout --supervise --interval 30
```

Ini menjalankan:
1. **Daemon scan** tiap 30 menit (mode GMGN kalau sesi valid, fallback publik kalau tidak)
2. **Session Keeper** di `http://localhost:8787` — buka di browser yang sama dengan
   tempat kamu login gmgn.ai, tekan satu tombol: token dibaca otomatis dari
   `localStorage` dan disimpan. **Tanpa copy-paste** (ada opsi tempel manual /
   "Copy as cURL" kalau localStorage tidak terbaca).
3. **Ping Telegram** berisi tombol **⚡ Refresh Sesi Sekarang** setiap sesi
   kedaluwarsa (default tiap 20 menit, `SCOUT_REFRESH_PING_MIN`).

Jadi rutinitasmu cuma: dapat ping di Telegram → ketuk → satu klik → selesai (~10 detik).
Kalau malas, biarkan saja: scanner tetap jalan pakai mode publik.

Batasan jujur: Cloudflare tetap memblokir akses "murni bot" dari IP server
(sudah diuji dengan TLS fingerprint browser — API tetap 403). Karena itu sesi
tetap perlu berasal dari browser kamu; yang bisa diotomasi adalah semaksimal mungkin.

## Jalan otomatis di GitHub Actions (tanpa VPS) ⚡

Workflow sudah tersedia: `.github/workflows/scan.yml` — **scan tiap 2 jam**, report
di-upload sebagai artifact (30 hari), dan temuan dikirim ke Telegram.

Setup sekali (repo → **Settings → Secrets and variables → Actions → New repository secret**):

| Secret | Isi |
|---|---|
| `TG_BOT_TOKEN` | token bot dari @BotFather |
| `TG_CHAT_ID` | id chat penerima |
| `GMGN_AUTH` | `Bearer eyJ...` (opsional) |
| `GMGN_COOKIE` | `__cf_bm=...` (opsional) |
| `GMGN_UA` | User-Agent browser (opsional) |

Jalankan sekarang: tab **Actions → memecoin-scout → Run workflow**.

> ℹ️ Token GMGN hanya ~30 menit, jadi run terjadwal biasanya akan **fallback
> otomatis ke mode publik** (GeckoTerminal + DexScreener). Kalau mau mode GMGN,
> perbarui secret `GMGN_AUTH` lalu jalankan manual — jadwal 2 jam tetap jalan
> sebagai safety net.

## Cron alternatif (VPS)

```bash
# tiap 2 jam tanpa daemon
0 */2 * * * cd /path/memecoin-scout && /usr/bin/python3 -m scout --out reports >> scout.log 2>&1
```
