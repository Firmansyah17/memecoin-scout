"""Integrasi GMGN asli via sesi browser (Authorization Bearer + cookie Cloudflare).

Cara pakai: isi di .env
    GMGN_COOKIE=...       # header Cookie dari request gmgn.ai (ada __cf_bm)
    GMGN_AUTH=Bearer ...  # header Authorization dari request yang sama
    GMGN_UA=...           # User-Agent browser kamu (opsional tapi disarankan)
atau simpan JSON sesi di gmgn_session.json ({"cookie":..., "authorization":...}).

Catatan: token berlaku ~30 menit; setelah kedaluwarsa ambil ulang dari browser.
"""
import base64
import json
import os
import time

from .config import Config
from .http import MISC_CLIENT

BASE = "https://gmgn.ai"
CHAIN = "sol"


# ---------------------------------------------------------------- session
def load_session(cfg: Config) -> dict | None:
    """Gabungkan env + file sesi jadi satu dict header."""
    sess = {"cookie": cfg.gmgn_cookie or "", "authorization": cfg.gmgn_auth or "",
            "user_agent": cfg.gmgn_ua or "", "client_id": "", "device_id": ""}
    if os.path.exists(cfg.gmgn_session_file):
        try:
            with open(cfg.gmgn_session_file, encoding="utf-8") as f:
                data = json.load(f)
            for k, v in data.items():
                if not k.startswith("_") and v and not sess.get(k):
                    sess[k] = v
        except Exception:  # noqa: BLE001
            pass
    if not sess["cookie"] or not sess["authorization"]:
        return None
    if not sess["authorization"].startswith("Bearer "):
        sess["authorization"] = "Bearer " + sess["authorization"]
    return sess


def jwt_expiry(auth: str) -> dict:
    """Baca exp token JWT (tanpa verifikasi) -> info kedaluwarsa."""
    try:
        token = auth.split("Bearer ")[-1]
        body = token.split(".")[1]
        body += "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(body))
        exp = payload.get("exp", 0)
        return {"exp": exp, "valid": time.time() < exp,
                "left_min": round((exp - time.time()) / 60, 1)}
    except Exception:  # noqa: BLE001
        return {"exp": 0, "valid": False, "left_min": 0}


def _headers(sess: dict) -> dict:
    h = {"Accept": "application/json, text/plain, */*",
         "Accept-Language": "en-US,en;q=0.5",
         "Origin": BASE, "Referer": BASE + "/?chain=sol",
         "User-Agent": sess.get("user_agent") or
         "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
         "Authorization": sess["authorization"], "Cookie": sess["cookie"]}
    return h


def _query(sess: dict, extra: dict | None = None) -> dict:
    q = {"device_id": sess.get("device_id") or "",
         "client_id": sess.get("client_id") or "",
         "from_app": "gmgn", "app_lang": "en-US", "os": "web",
         "tz_name": "Asia/Singapore", "tz_offset": "28800"}
    q.update(extra or {})
    return {k: v for k, v in q.items() if v != ""}


# ------------------------------------------------------------- rank board
def rank_tokens(sess: dict, interval: str = "1h", limit: int = 100,
                orderby: str = "swaps", max_marketcap: float | None = None) -> list[dict]:
    """Board runner GMGN. interval: 5m/1h/6h/24h."""
    extra = {"orderby": orderby, "direction": "desc", "limit": str(limit)}
    if max_marketcap:
        extra["max_marketcap"] = str(int(max_marketcap))
    r = MISC_CLIENT.get(f"{BASE}/api/v1/rank/{CHAIN}/swaps/{interval}",
                        params=_query(sess, extra), headers=_headers(sess), timeout=25)
    if r is None or getattr(r, "status_code", 0) != 200:
        return []
    try:
        return (r.json().get("data") or {}).get("rank") or []
    except Exception:  # noqa: BLE001
        return []


# --------------------------------------------------------------- detail
def token_stat(sess: dict, mint: str) -> dict:
    r = MISC_CLIENT.get(f"{BASE}/api/v1/token_stat/{CHAIN}/{mint}",
                        params=_query(sess), headers=_headers(sess), timeout=20)
    if r is None or getattr(r, "status_code", 0) != 200:
        return {}
    try:
        return r.json().get("data") or {}
    except Exception:  # noqa: BLE001
        return {}


def token_dev(sess: dict, mint: str) -> dict:
    r = MISC_CLIENT.get(f"{BASE}/api/v1/token_dev_info/{CHAIN}/{mint}",
                        params=_query(sess), headers=_headers(sess), timeout=20)
    if r is None or getattr(r, "status_code", 0) != 200:
        return {}
    try:
        return r.json().get("data") or {}
    except Exception:  # noqa: BLE001
        return {}


# ------------------------------------------------------------ normalisasi
def _f(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def normalize(row: dict, tokstat: dict | None = None) -> dict:
    """Row GMGN -> dict seragam dengan kandidat scanner lain."""
    now = time.time()
    mc = _f(row.get("market_cap"))
    ath = _f(row.get("history_highest_market_cap"))
    created = _f(row.get("creation_timestamp") or row.get("open_timestamp"))
    age_h = round((now - created) / 3600, 1) if created else 0.0
    dd = round((ath - mc) / ath * 100, 1) if ath > 0 and mc > 0 else None
    x = (row.get("twitter_username") or "").strip() or None
    tg = (row.get("telegram") or "").strip() or None
    web = (row.get("website") or "").strip() or None
    status = str(row.get("launchpad_status", ""))
    extra = {
        "holder_count": int(_f(row.get("holder_count"))),
        "top10_rate": round(_f(row.get("top_10_holder_rate")) * 100, 1),
        "bundler_rate": round(_f(row.get("bundler_rate")) * 100, 1),
        "smart_degen": int(_f(row.get("smart_degen_count"))),
        "renowned": int(_f(row.get("renowned_count"))),
        "sniper": int(_f(row.get("sniper_count"))),
        "visiting": int(_f(row.get("visiting_count"))),
        "cto": bool(_f(row.get("cto_flag"))),
        "creator_close": str(row.get("creator_token_status")) == "creator_close" or bool(row.get("creator_close")),
        "renounced_mint": bool(_f(row.get("renounced_mint"))),
        "renounced_freeze": bool(_f(row.get("renounced_freeze_account"))),
        "honeypot": bool(_f(row.get("is_honeypot"))),
        "rug_ratio": round(_f(row.get("rug_ratio")) * 100, 1),
        "dev_hold": round(_f(row.get("dev_team_hold_rate")) * 100, 1),
        "launchpad": row.get("launchpad"),
        "swaps": int(_f(row.get("swaps"))),
        "sell_tax": _f(row.get("sell_tax")),
        "buy_tax": _f(row.get("buy_tax")),
    }
    if tokstat:
        extra["holder_count"] = int(_f(tokstat.get("holder_count"), extra["holder_count"]))
        extra["degen_call"] = int(_f(tokstat.get("degen_call_count")))
        extra["signal_count"] = int(_f(tokstat.get("signal_count")))
    return {
        "mint": row.get("address"),
        "name": row.get("name"),
        "symbol": row.get("symbol"),
        "mcap": mc,
        "ath": ath,
        "dd_pct": dd,
        "price": _f(row.get("price")),
        "liq": _f(row.get("liquidity")),
        "vol24": _f(row.get("volume")),
        "chg24": _f(row.get("price_change_percent")),
        "chg1": _f(row.get("price_change_percent1h")),
        "chg5m": _f(row.get("price_change_percent5m")),
        "age_h": age_h,
        "x": x, "tg": tg, "web": web,
        "twitter_dup": bool(_f(row.get("twitter_dup"))),
        "twitter_del_posts": int(_f(row.get("twitter_del_post_token_count"))),
        "bonding": "belum" if status == "0" else "sudah",
        "migrated_to": row.get("migrated_pool_exchange") or None,
        "dex": row.get("migrated_pool_exchange") or row.get("pool_type_str") or "",
        "socials_n": sum(1 for v in (x, tg, web) if v),
        "sources": ["gmgn:rank"],
        **extra,
    }


def probe(cfg: Config) -> dict:
    """Cek cepat koneksi sesi GMGN (dipakai --gmgn-check)."""
    sess = load_session(cfg)
    if not sess:
        return {"ok": False, "reason": "GMGN_COOKIE / GMGN_AUTH belum diisi (atau gmgn_session.json kosong)"}
    age = jwt_expiry(sess["authorization"])
    rows = rank_tokens(sess, "1h", limit=3)
    return {"ok": bool(rows), "jwt": age, "samples": [(r.get("symbol"), r.get("market_cap")) for r in rows]}
