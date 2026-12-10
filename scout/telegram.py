"""Notifikasi Telegram per temuan."""
import html
import json

from .http import MISC_CLIENT

API = "https://api.telegram.org/bot{token}/{method}"


def enabled(cfg) -> bool:
    return bool(cfg.tg_token and cfg.tg_chat)


def send(cfg, text: str, disable_preview: bool = True) -> dict:
    if not enabled(cfg):
        return {"ok": False, "reason": "TG_BOT_TOKEN / TG_CHAT_ID belum diisi"}
    r = MISC_CLIENT.post(API.format(token=cfg.tg_token, method="sendMessage"),
                         json={"chat_id": cfg.tg_chat, "text": text,
                               "parse_mode": "HTML", "disable_web_page_preview": disable_preview},
                         timeout=15)
    try:
        return r.json()
    except Exception:  # noqa: BLE001
        return {"ok": False, "status": getattr(r, "status_code", 0)}


def format_alert(c: dict) -> str:
    e = html.escape
    nar = (c.get("narrative") or {}).get("label", "-")
    lines = [
        f"🐸 <b>{e(c.get('symbol') or '?')} — {e(c.get('name') or '')}</b>  · skor <b>{c.get('score')}/100</b>",
        f"MCap ${c.get('mcap') or 0:,.0f} · dump {c.get('dd_pct', 0):.0f}% dari ATH · {e(c.get('shape') or '-')}",
        f"Liq ${c.get('liq') or 0:,.0f} · Vol24 ${c.get('vol24') or 0:,.0f} · turnover {c.get('turnover', 0)}x",
        f"Narasi: {e(nar)}",
    ]
    if c.get("holder_count") is not None:
        lines.append(f"Holders {c.get('holder_count')} · top10 {c.get('top10_rate',0)}% · "
                     f"smart {c.get('smart_degen',0)} · {'CTO' if c.get('cto') else 'non-CTO'} · "
                     f"{'belum bonding' if c.get('bonding')=='belum' else 'sudah bonding'}")
    if c.get("x"):
        lines.append(f'X: <a href="{e(c["x"])}">{e(c["x"])}</a>')
    lines.append(f'<a href="https://gmgn.ai/sol/token/{c["mint"]}">GMGN</a> · '
                 f'<a href="https://dexscreener.com/solana/{c.get("pair") or c["mint"]}">DexScreener</a>')
    lines.append(f'<code>{c["mint"]}</code>')
    lines.append("⚠️ DYOR, bukan nasihat keuangan")
    return "\n".join(lines)


def send_findings(cfg, cands: list[dict]) -> list[dict]:
    """Kirim tiap kandidat yang lolos alert_score sebagai pesan terpisah."""
    results = []
    for c in cands:
        if c["score"] >= cfg.alert_score:
            res = send(cfg, format_alert(c))
            results.append({"mint": c["mint"], "symbol": c.get("symbol"), "tg": res})
    return results


def send_refresh_ping(cfg, url: str, age_min=None) -> dict:
    """Pengingat: tombol 1-klik untuk menyegarkan sesi GMGN dari browser."""
    if not enabled(cfg):
        return {"ok": False, "reason": "telegram belum diatur"}
    umur = f"terakhir disimpan {int(age_min)} menit lalu" if age_min is not None else "belum ada sesi"
    text = ("🔑 <b>Sesi GMGN perlu disegarkan</b>\n"
            f"Sesi {umur}. Ketuk tombol di bawah (dari HP/komputer yang sama dengan scanner), "
            "lalu tekan <b>Deteksi & Simpan</b> — ±10 detik, tanpa copy-paste.\n"
            "<i>Setelah tersimpan, scan berikutnya otomatis pakai mode GMGN.</i>")
    kb = {"inline_keyboard": [[{"text": "⚡ Refresh Sesi Sekarang", "url": url}]]}
    r = MISC_CLIENT.post(API.format(token=cfg.tg_token, method="sendMessage"),
                         json={"chat_id": cfg.tg_chat, "text": text, "parse_mode": "HTML",
                               "disable_web_page_preview": True, "reply_markup": kb}, timeout=15)
    try:
        return r.json()
    except Exception:  # noqa: BLE001
        return {"ok": False, "status": getattr(r, "status_code", 0)}
