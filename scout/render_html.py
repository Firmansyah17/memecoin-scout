"""Render report JSON -> HTML satu file (inline CSS, aman untuk preview)."""
import json
import sys
import html as H


def fmt_usd(v):
    if v is None:
        return "–"
    if v >= 1e6:
        return f"${v/1e6:.2f}M"
    if v >= 1e3:
        return f"${v/1e3:.1f}K"
    return f"${v:.0f}"


def fmt_price(v):
    if v is None:
        return "–"
    if v >= 1:
        return f"${v:,.4f}"
    if v >= 1e-4:
        return f"${v:.6f}"
    return "$" + f"{v:.10f}".rstrip("0")


def badge(score):
    if score >= 70:
        return ("#16a34a", "LAYAK PANTAU")
    if score >= 55:
        return ("#ca8a04", "PANTAU")
    return ("#ea580c", "PERHATIKAN")


CSS = """
:root{--bg:#0b0f1a;--card:#121a2b;--line:#1e2a44;--txt:#e6edf7;--mut:#8ea0c0;--ok:#22c55e;--warn:#f59e0b;--bad:#ef4444}
*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(160deg,#0b0f1a 0%,#0e1526 60%,#0b1220 100%);color:var(--txt);
font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Arial;padding:32px 18px 60px}
.wrap{max-width:980px;margin:0 auto}
h1{font-size:26px;letter-spacing:.3px}
.sub{color:var(--mut);font-size:13px;margin-top:6px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0}
.chip{background:#0f1930;border:1px solid var(--line);color:#b8c7e2;font-size:12px;
padding:6px 11px;border-radius:999px}
.chip b{color:#fff}
.notice{background:#1a1408;border:1px solid #45380f;color:#e8c76b;font-size:12.5px;
padding:12px 14px;border-radius:12px;margin:14px 0;line-height:1.55}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin:16px 0;
box-shadow:0 10px 30px rgba(0,0,0,.25)}
.chead{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.sym{font-size:20px;font-weight:700}
.nm{color:var(--mut);font-size:13px;margin-top:2px}
.scorebox{text-align:right}
.score{font-size:26px;font-weight:800}
.bdg{display:inline-block;font-size:10.5px;font-weight:700;letter-spacing:.6px;padding:3px 9px;border-radius:999px;color:#04120a;margin-top:3px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:16px 0 6px}
.stat{background:#0e1626;border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.stat .k{font-size:10.5px;letter-spacing:.7px;color:var(--mut);text-transform:uppercase}
.stat .v{font-size:15px;font-weight:700;margin-top:3px}
.stat .x{font-size:11px;color:var(--mut);margin-top:1px}
.row{font-size:13px;color:#c7d3e8;margin-top:10px;line-height:1.6}
.row b{color:#fff}
.why{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.tag{font-size:11.5px;background:#0d2418;border:1px solid #1d4a30;color:#7ee2a8;padding:4px 9px;border-radius:999px}
.flag{font-size:11.5px;background:#2a1210;border:1px solid #5b2320;color:#fda4a4;padding:4px 9px;border-radius:999px}
.links{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.lnk{font-size:12px;color:#9ecbff;text-decoration:none;border:1px solid #23395e;background:#0e1a30;
padding:6px 12px;border-radius:9px}
.lnk:hover{background:#13294a}
.mint{font-family:ui-monospace,monospace;font-size:11px;color:#93a4c4;margin-top:12px;word-break:break-all}
.tgprev{background:#101c2c;border:1px solid #1d3a56;border-radius:14px;padding:16px;margin-top:10px;font-size:13px;line-height:1.7}
.foot{color:#5f7192;font-size:11.5px;line-height:1.6;margin-top:26px}
h2{font-size:16px;margin:26px 0 4px;color:#cfe0ff}
"""


def render(doc: dict) -> str:
    crit = doc.get("criteria", {})
    stats = doc.get("stats", {})
    results = doc.get("results", [])
    gen = doc.get("generated_at", "")
    gmgn = stats.get("gmgn", {})
    gmgn_ok = gmgn.get("ok")

    chips = [
        f"Dump <b>{crit.get('dd_min', 70):.0f}–{crit.get('dd_max', 90):.0f}%</b> dari ATH",
        f"MCap ≤ <b>{fmt_usd(crit.get('max_mcap', 10000))}</b>",
        "Chart <b>akumulasi / pump&dump</b>",
        "X + komunitas <b>aktif</b>",
        "Mint & freeze <b>revoke</b>",
        "Auto-report <b>Telegram</b> ⚡",
    ]
    out = [f"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Memecoin Scout — Laporan</title><style>{CSS}</style></head><body><div class="wrap">
<h1>🐸 Memecoin Scout — Laporan Runner</h1>
<div class="sub">Dibuat {gen} · chain Solana (pump.fun/pumpswap) · laporan otomatis</div>
<div class="chips">{"".join(f'<span class="chip">{c}</span>' for c in chips)}</div>"""]

    src_note = (
        f"<b>Sumber kandidat:</b> GeckoTerminal {stats.get('geckoterminal', {}).get('trending', 0)} trending + "
        f"{stats.get('geckoterminal', {}).get('new', 0)} new pools · DexScreener "
        f"{stats.get('dexscreener', {}).get('boosts', 0)} boosts + "
        f"{stats.get('dexscreener', {}).get('profiles', 0)} profiles + "
        f"{stats.get('dexscreener', {}).get('search', 0)} hasil search → "
        f"<b>{stats.get('total_mints', 0)} mint unik</b> disaring. "
        f"GMGN: {'data masuk ✅' if gmgn_ok else 'diblokir Cloudflare tanpa cookie — pakai proxy feed ❌'}."
    )
    out.append(f'<div class="notice">⚠️ <b>DYOR — bukan nasihat keuangan.</b> Token mcap &lt;$10K = risiko ekstrem '
               f'(likuiditas tipis, bisa rug). &nbsp;·&nbsp; {src_note}</div>')

    if not results:
        out.append('<div class="card"><b>Tidak ada token yang lolos filter di run ini.</b> '
                   '<div class="row">Feed berubah cepat — jalankan ulang beberapa jam lagi, '
                   'atau longgarkan window dump (mis. 60–95%) / mcap (mis. $25K).</div></div>')

    for i, c in enumerate(results, 1):
        col, label = badge(c.get("score", 0))
        nar = (c.get("narrative") or {}).get("label", "–")
        why = "".join(f'<span class="tag">✓ {H.escape(w)}</span>' for w in c.get("why") or [])
        flags = "".join(f'<span class="flag">⚠ {H.escape(f)}</span>' for f in c.get("flags") or [])
        links = (f'<a class="lnk" href="https://gmgn.ai/sol/token/{c["mint"]}">GMGN ↗</a>'
                 f'<a class="lnk" href="https://dexscreener.com/solana/{c.get("pair") or c["mint"]}">DexScreener ↗</a>'
                 f'<a class="lnk" href="https://solscan.io/token/{c["mint"]}">Solscan ↗</a>')
        if c.get("x"):
            links += f'<a class="lnk" href="{H.escape(c["x"])}">X / Twitter ↗</a>'
        out.append(f"""
<div class="card">
  <div class="chead">
    <div><div class="sym">#{i} &nbsp;{H.escape(c.get('symbol') or '?')}</div>
    <div class="nm">{H.escape(c.get('name') or '')} · {H.escape(str(c.get('dex') or ''))} ·
    {'belum bonding' if c.get('bonding') == 'belum' else 'sudah bonding'} · umur {c.get('age_h', 0):.0f} jam</div></div>
    <div class="scorebox"><div class="score" style="color:{col}">{c.get('score', 0)}<span style="font-size:13px;color:var(--mut)">/100</span></div>
    <span class="bdg" style="background:{col}">{label}</span></div>
  </div>
  <div class="grid">
    <div class="stat"><div class="k">MCap</div><div class="v">{fmt_usd(c.get('mcap'))}</div><div class="x">24h {c.get('chg24') or 0:+.1f}%</div></div>
    <div class="stat"><div class="k">Dump dari ATH</div><div class="v">{c.get('dd_pct', 0):.0f}%</div><div class="x">{fmt_price(c.get('ath'))} → {fmt_price(c.get('price'))}</div></div>
    <div class="stat"><div class="k">Likuiditas</div><div class="v">{fmt_usd(c.get('liq'))}</div><div class="x">turnover {c.get('turnover', 0)}x</div></div>
    <div class="stat"><div class="k">Volume 24h</div><div class="v">{fmt_usd(c.get('vol24'))}</div><div class="x">run-up {c.get('runup_pct', 0):.0f}%</div></div>
    <div class="stat"><div class="k">Pola chart</div><div class="v" style="text-transform:capitalize">{H.escape(str(c.get('shape') or '–'))}</div>
      <div class="x">acc {c.get('acc_score')} · p&amp;d {c.get('pumpdump_score')}</div></div>
    <div class="stat"><div class="k">Narasi</div><div class="v" style="font-size:13px">{H.escape(nar)}</div>
      <div class="x">{'mint & freeze revoke ✔' if c.get('auth_checked') and not c.get('mint_auth') and not c.get('freeze_auth') else 'cek authority manual'}</div></div>
  </div>
  <div class="row"><b>Kenapa:</b> {H.escape('; '.join(c.get('why') or []) or '–')}</div>
  <div class="why">{why}{flags}</div>
  <div class="links">{links}</div>
  <div class="mint">mint: {c['mint']}</div>
</div>""")

    out.append("""
<h2>⚡ Tampilan alert Telegram (dikirim otomatis per temuan)</h2>
<div class="tgprev">🐸 <b>SATINU — Satoshi Inu</b> · skor <b>78/100</b><br>
MCap $2.3K · dump 88% dari ATH · pump&amp;dump<br>
Liq $2.5K · Vol24 $441K · turnover 175x<br>
Narasi: Animal meta + lore komunitas berjalan<br>
X: <span style="color:#9ecbff">x.com/thesatinu</span> · GMGN · DexScreener<br>
<code style="font-size:11px;color:#93a4c4">wjtfbqJa…pump</code><br>
<span style="color:#e8c76b">⚠️ DYOR, bukan nasihat keuangan</span></div>
<div class="foot">⚠️ Disklaimer: laporan ini hasil otomasi atas data publik (DexScreener, GeckoTerminal, RPC Solana).
Tidak memverifikasi siapa pemilik token, distribusi holder, atau apakah developer sudah menjual.
Skor tinggi bukan jaminan profit — token mcap mikro bisa kehilangan 100% nilainya kapan pun.
Selalu cek holder/top wallet &amp; riwayat dev sebelum membeli. Ini bukan nasihat keuangan.</div>
</div></body></html>""")
    return "".join(out)


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else None
    dst = sys.argv[2] if len(sys.argv) > 2 else "report.html"
    if not src:
        import glob
        src = sorted(glob.glob("report_*.json"))[-1]
    with open(src, encoding="utf-8") as f:
        doc = json.load(f)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(render(doc))
    print("wrote", dst, "from", src)
