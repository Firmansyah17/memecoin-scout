"""Render laporan Markdown (+ data JSON)."""
import datetime as dt
import json
import os


def _fmt_usd(v):
    if v is None:
        return "-"
    if v >= 1_000_000:
        return f"${v/1e6:.2f}M"
    if v >= 1_000:
        return f"${v/1e3:.1f}K"
    return f"${v:.0f}"


def _fmt_price(v):
    """Harga microcap jangan dibulatkan jadi $0."""
    if v is None:
        return "-"
    if v >= 1:
        return f"${v:,.4f}"
    if v >= 1e-4:
        return f"${v:.6f}"
    s = f"{v:.10f}"
    return "$" + s.rstrip("0")


def _badge(c: dict) -> str:
    return "🟢 LAYAK" if c["score"] >= 70 else "🟡 PANTAU" if c["score"] >= 55 else "🟠 PERHATIKAN"


def build_report(cands: list[dict], stats: dict, cfg, path_md: str) -> str:
    now = dt.datetime.now(dt.timezone.utc).astimezone(dt.timezone(dt.timedelta(hours=8)))
    lines = [
        "# 🐸 Memecoin Scout Report",
        f"**Waktu:** {now:%Y-%m-%d %H:%M} WITA · **Chain:** {cfg.chain}",
        f"**Kriteria:** dump {cfg.dd_min:.0f}–{cfg.dd_max:.0f}% dari ATH · mcap ≤ "
        f"{_fmt_usd(cfg.max_mcap)} · umur {cfg.min_age_h:.0f}j–{cfg.max_age_d:.0f}h "
        f"· liq ≥ {_fmt_usd(cfg.min_liq)} · " + ("wajib ada X · " if cfg.require_x else "") +
        "chart akumulasi / pump&dump · narasi hidup", "",
        "> ⚠️ **DYOR — bukan nasihat keuangan.** Token mcap <$10K = risiko ekstrem "
        "(low liq, mudah di-dump, bisa rug). Status bonding & ATH diambil dari GMGN "
        "(launchpad_status & history_highest_market_cap).",
        "",
        "## Sumber kandidat",
        f"- GeckoTerminal: {stats['geckoterminal']['trending']} trending + {stats['geckoterminal']['new']} new pools",
        f"- DexScreener: {stats['dexscreener']['boosts']} boosts + {stats['dexscreener']['search']} hasil search",
        f"- GMGN: {stats['gmgn'].get('via')} — " + ("✅ data masuk" if stats['gmgn'].get('ok') else "❌ tidak bisa diakses dari server ini")
        + (f" · board: {stats['gmgn'].get('intervals')}" if stats['gmgn'].get("intervals") else ""),
        "",
        f"**Kandidat lolos filter:** {len(cands)} token (dari {stats.get('total_mints', 0)} mint unik)",
        "",
    ]
    if not cands:
        lines.append("_Tidak ada token yang lolos semua filter di run ini. "
                     "Coba longgarkan SCOUT_DD_MAX / SCOUT_MAX_MCAP atau jalankan lagi (feed berubah cepat)._")
    for i, c in enumerate(cands, 1):
        nar = c.get("narrative") or {}
        lines += [
            f"## {i}. {c.get('symbol') or '?'} — {c.get('name') or ''} {_badge(c)} · skor **{c['score']}/100**",
            "",
            f"- **Mint:** `{c['mint']}`",
            f"- **MCap:** {_fmt_usd(c.get('mcap'))} (24h {c.get('chg24') or 0:+.1f}%) · "
            f"**Likuiditas:** {_fmt_usd(c.get('liq'))} · **Vol24:** {_fmt_usd(c.get('vol24'))} · "
            f"turnover {c.get('turnover', 0)}x",
            f"- **Dump:** {c.get('dd_pct', 0):.0f}% dari ATH · ATH {_fmt_price(c.get('ath'))} → "
            f"harga {_fmt_price(c.get('price'))}"
            + (f" · run-up {c['runup_pct']:.0f}%" if c.get("runup_pct") else ""),
            f"- **Pola:** {c.get('shape')} (acc {round(c.get('acc_score') or 0)} / "
            f"pump&dump {round(c.get('pumpdump_score') or 0)}"
            + (f", range {c.get('range_pct')}%, vol pasca-ATH {c.get('vol_ratio')}x)" 
               if c.get("range_pct") is not None else ")"),
            f"- **Status:** {'belum bonding' if c.get('bonding') == 'belum' else 'sudah bonding'} "
            f"· DEX: {c.get('dex')}",
            f"- **Komunitas:** X {'✅' if c.get('x') else '❌'} {c.get('x') or ''} · "
            f"TG {'✅' if c.get('tg') else '❌'} · Web {'✅' if c.get('web') else '❌'} · "
            f"umur {c.get('age_h', 0):.0f} jam",
            f"- **Narasi:** {nar.get('label')}",
        ]
        if c.get("holder_count") is not None:
            lines.append(
                f"- **On-chain (GMGN):** {c.get('holder_count')} holder · top10 {c.get('top10_rate', 0)}% · "
                f"bundler {c.get('bundler_rate', 0)}% · smart {c.get('smart_degen', 0)} · "
                f"rug_ratio {c.get('rug_ratio', 0)}% · "
                f"{'CTO' if c.get('cto') else 'non-CTO'} · visiting {c.get('visiting', 0)}")
        lines += [
            f"- **Kenapa:** " + ("; ".join(c.get("why") or []) or "-"),
        ]
        if c.get("flags"):
            lines.append(f"- **⚠️ Flag:** " + "; ".join(c["flags"]))
        links = [f"[GMGN](https://gmgn.ai/sol/token/{c['mint']})",
                 f"[DexScreener](https://dexscreener.com/solana/{c.get('pair') or c['mint']})"]
        if c.get("x"):
            links.append(f"[X]({c['x']})")
        lines += ["- " + " · ".join(links), ""]

    os.makedirs(os.path.dirname(path_md) or ".", exist_ok=True)
    with open(path_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return "\n".join(lines)


def build_json(cands: list[dict], stats: dict, cfg, path: str) -> None:
    payload = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "stats": stats,
               "criteria": {"max_mcap": cfg.max_mcap, "dd_min": cfg.dd_min, "dd_max": cfg.dd_max,
                            "min_age_h": cfg.min_age_h, "max_age_d": cfg.max_age_d},
               "results": cands}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
