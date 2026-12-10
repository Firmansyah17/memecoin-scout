"""Harvester kandidat: GMGN (opsional, butuh cookie) + GeckoTerminal + DexScreener.

GMGN memblokir akses bot murni (Cloudflare). Kalau GMGN_COOKIE diisi, scanner
mencoba endpoint GMGN dulu; kalau tidak, ia memakai GeckoTerminal trending/new
pools + DexScreener boosts/search sebagai proksi "runner" (pool yang sama yang
muncul di feed GMGN).
"""
import json
import re
from typing import Any

from .http import DS_CLIENT, GT_CLIENT, MISC_CLIENT
from .config import Config

GT = "https://api.geckoterminal.com/api/v2"
DS = "https://api.dexscreener.com"
GJ = {"Accept": "application/json"}

_ADDR_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def _ok(r) -> bool:
    return r is not None and getattr(r, "status_code", 0) == 200


def _mint_from(obj: dict) -> str | None:
    for k in ("address", "token_address", "base_address", "mint", "token", "tokenAddress"):
        v = obj.get(k)
        if isinstance(v, str) and _ADDR_RE.match(v):
            return v
    return None


def _iter_dicts(node: Any, depth: int = 0):
    """Cari semua dict/list di struktur JSON GMGN yang bentuknya tak terdokumentasi."""
    if depth > 6:
        return
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _iter_dicts(v, depth + 1)
    elif isinstance(node, list):
        for v in node:
            yield from _iter_dicts(v, depth + 1)


# ---------------------------------------------------------------- GMGN
def gmgn_harvest(cfg: Config, add) -> dict:
    """Endpoint publik GMGN. Butuh cookie browser asli (lihat README)."""
    stat = {"tried": True, "ok": False, "via": "cookie", "endpoints": []}
    if not cfg.gmgn_cookie:
        stat.update(ok=False, via="bulk-blokir-cloudflare (tanpa cookie)")
        return stat

    headers = {"Cookie": cfg.gmgn_cookie, "Accept": "application/json",
               "Referer": "https://gmgn.ai/", "Origin": "https://gmgn.ai"}
    if cfg.gmgn_ua:
        headers["User-Agent"] = cfg.gmgn_ua  # cf_clearance terikat UA browser kamu
    urls = [
        "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/1h?orderby=swaps&direction=desc&limit=50",
        "https://gmgn.ai/defi/quotation/v1/pairs/sol/new_pairs?limit=50&orderby=open_timestamp&direction=desc",
        "https://gmgn.ai/defi/quotation/v1/rank/sol/swaps/24h?orderby=swaps&direction=desc&limit=50",
    ]
    for u in urls:
        r = MISC_CLIENT.get(u, headers=headers, timeout=20, retries=1)
        entry = {"url": u.split("gmgn.ai")[-1].split("?")[0], "status": getattr(r, "status_code", 0)}
        stat["endpoints"].append(entry)
        if not _ok(r):
            continue
        try:
            data = r.json()
        except Exception:  # noqa: BLE001
            continue
        # simpan sampel mentah sekali agar mudah diadaptasi
        if not stat.get("sample_saved"):
            try:
                first = next((d for d in _iter_dicts(data) if _mint_from(d)), None)
                if first:
                    with open("gmgn_sample.json", "w", encoding="utf-8") as f:
                        json.dump(first, f, indent=2, ensure_ascii=False)
                    stat["sample_saved"] = True
            except Exception:  # noqa: BLE001
                pass
        n = 0
        for d in _iter_dicts(data):
            mint = _mint_from(d)
            if mint:
                add(mint, source=f"gmgn:{entry['url']}", name=d.get("symbol") or d.get("name"))
                n += 1
        entry["found"] = n
        if n:
            stat["ok"] = True
    return stat


# ------------------------------------------------------------ GeckoTerminal
def gt_harvest(add) -> dict:
    stat = {"trending": 0, "new": 0}
    for page in (1, 2, 3):
        r = GT_CLIENT.get(f"{GT}/networks/solana/trending_pools", params={"page": page}, headers=GJ)
        if not _ok(r):
            continue
        for p in r.json().get("data") or []:
            mint = p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id", "")
            if mint.startswith("solana_"):
                add(mint.split("_", 1)[1], source="gt:trending", name=p["attributes"].get("name"))
                stat["trending"] += 1
    for page in (1, 2, 3, 4, 5):
        r = GT_CLIENT.get(f"{GT}/networks/solana/new_pools", params={"page": page}, headers=GJ)
        if not _ok(r):
            continue
        for p in r.json().get("data") or []:
            mint = p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id", "")
            if mint.startswith("solana_"):
                add(mint.split("_", 1)[1], source="gt:new_pools", name=p["attributes"].get("name"))
                stat["new"] += 1
    # pool per-DEX (pumpswap/raydium/meteora = kandidat sudah bonding bermutu)
    for dex in ("pumpswap", "raydium", "meteora"):
        for page in (1, 2):
            r = GT_CLIENT.get(f"{GT}/networks/solana/dexes/{dex}/pools",
                              params={"page": page, "sort": "h24_volume_usd_desc"}, headers=GJ)
            if not _ok(r):
                continue
            for p in r.json().get("data") or []:
                mint = p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id", "")
                if mint.startswith("solana_"):
                    add(mint.split("_", 1)[1], source=f"gt:{dex}", name=p["attributes"].get("name"))
                    stat.setdefault("dex_pools", 0)
                    stat["dex_pools"] += 1
    return stat


# ------------------------------------------------------------- DexScreener
DS_KEYWORDS = ("pump.fun", "pumpswap", "memecoin", "cat", "dog", "inu", "ai agent",
               "trump", "bonk", "wif", "frog", "pepe", "chill", "moon", "based", "community")


def ds_harvest(add) -> dict:
    stat = {"boosts": 0, "profiles": 0, "search": 0}
    for page in (1, 2, 3):
        r = DS_CLIENT.get(f"{DS}/token-boosts/latest/v1", params={"page": page})
        if _ok(r):
            for it in r.json() or []:
                if it.get("chainId") == "solana":
                    mint = it.get("tokenAddress")
                    if mint and _ADDR_RE.match(mint):
                        add(mint, source="ds:boosts", desc=it.get("description"))
                        stat["boosts"] += 1
    r = DS_CLIENT.get(f"{DS}/token-profiles/latest/v1")
    if _ok(r):
        for it in r.json() or []:
            if it.get("chainId") == "solana":
                mint = it.get("tokenAddress")
                if mint and _ADDR_RE.match(mint):
                    add(mint, source="ds:profiles", desc=it.get("description"))
                    stat["profiles"] += 1
    for kw in DS_KEYWORDS:
        r = DS_CLIENT.get(f"{DS}/latest/dex/search", params={"q": kw})
        if _ok(r):
            for p in r.json().get("pairs") or []:
                if p.get("chainId") == "solana":
                    mint = p.get("baseToken", {}).get("address")
                    if mint and _ADDR_RE.match(mint):
                        add(mint, source=f"ds:search:{kw}", name=p["baseToken"].get("symbol"))
                        stat["search"] += 1
    return stat


def harvest(cfg: Config) -> tuple[dict[str, dict], dict]:
    """Kumpulkan kandidat unik dari semua sumber."""
    cands: dict[str, dict] = {}

    def add(mint: str, source: str, name: str | None = None, desc: str | None = None):
        c = cands.setdefault(mint, {"mint": mint, "sources": [], "name": name,
                                    "symbol": None, "desc": None})
        if source not in c["sources"]:
            c["sources"].append(source)
        if name and not c.get("name"):
            c["name"] = name
        if desc and not c.get("desc"):
            c["desc"] = desc

    stats = {
        "gmgn": gmgn_harvest(cfg, add),
        "geckoterminal": gt_harvest(add),
        "dexscreener": ds_harvest(add),
    }
    return cands, stats


# ---------------------------------------------------------------- detail
def ds_token_info(mint: str) -> dict | None:
    """Ambil pair Solana terbaik dari DexScreener untuk satu mint."""
    r = DS_CLIENT.get(f"{DS}/latest/dex/tokens/{mint}")
    if not _ok(r):
        return None
    pairs = [p for p in (r.json().get("pairs") or []) if p.get("chainId") == "solana"]
    if not pairs:
        return None
    pair = max(pairs, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0)
    info = pair.get("info") or {}
    socials = {s.get("type"): s.get("url") for s in info.get("socials") or [] if s.get("type")}
    created = min([p.get("pairCreatedAt") or 0 for p in pairs if p.get("pairCreatedAt")] or [0])
    return {
        "mint": mint,
        "name": pair.get("baseToken", {}).get("name"),
        "symbol": pair.get("baseToken", {}).get("symbol"),
        "price_usd": _f(pair.get("priceUsd")),
        "mcap": _f(pair.get("marketCap")) or _f(pair.get("fdv")),
        "liq": _f((pair.get("liquidity") or {}).get("usd")),
        "vol24": _f((pair.get("volume") or {}).get("h24")),
        "vol6": _f((pair.get("volume") or {}).get("h6")),
        "vol1": _f((pair.get("volume") or {}).get("h1")),
        "chg24": _f((pair.get("priceChange") or {}).get("h24")),
        "chg1": _f((pair.get("priceChange") or {}).get("h1")),
        "chg6": _f((pair.get("priceChange") or {}).get("h6")),
        "dex": pair.get("dexId"),
        "pair": pair.get("pairAddress"),
        "created_ms": created,
        "x": socials.get("twitter"),
        "tg": socials.get("telegram"),
        "web": (info.get("websites") or [{}])[0].get("url") if info.get("websites") else None,
        "socials_n": len(info.get("socials") or []) + len(info.get("websites") or []),
    }


def _f(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def gt_pool_for_mint(mint: str) -> dict | None:
    """Pool terbaik (reserve terbesar) untuk mint di GeckoTerminal."""
    r = GT_CLIENT.get(f"{GT}/networks/solana/tokens/{mint}/pools", params={"page": 1}, headers=GJ)
    if not _ok(r):
        return None
    pools = r.json().get("data") or []
    best = None
    for p in pools:
        dex = p.get("relationships", {}).get("dex", {}).get("data", {}).get("id", "")
        try:
            reserve = float(p["attributes"].get("reserve_in_usd") or 0)
        except (TypeError, ValueError):
            reserve = 0.0
        item = {"id": p["id"].split("_", 1)[1] if "_" in p["id"] else p["id"],
                "dex": dex, "reserve": reserve,
                "name": p["attributes"].get("name")}
        if best is None or reserve > best["reserve"]:
            best = item
    return best


def gt_ohlcv(pool: str, timeframe: str, limit: int) -> list[list[float]]:
    r = GT_CLIENT.get(f"{GT}/networks/solana/pools/{pool}/ohlcv/{timeframe}",
                      params={"aggregate": 1, "limit": limit, "currency": "usd"}, headers=GJ)
    if not _ok(r):
        return []
    data = (r.json().get("data") or {}).get("attributes", {}).get("ohlcv_list") or []
    return sorted(data, key=lambda x: x[0])  # kronologis


def sol_mint_check(mint: str, rpc_urls: list[str]) -> dict:
    """Cek mint/freeze authority (anti-rug basic) via JSON-RPC."""
    out = {"mint_auth": None, "freeze_auth": None, "checked": False}
    for url in rpc_urls:
        try:
            r = MISC_CLIENT.post(url, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                            "params": [mint, {"encoding": "jsonParsed"}]}, timeout=15)
            if r is None or getattr(r, "status_code", 0) != 200:
                continue
            val = (r.json().get("result") or {}).get("value")
            if not val:
                return out
            data = val.get("data")
            if isinstance(data, dict) and "parsed" in data:
                info = data["parsed"].get("info", {})
                out.update(mint_auth=info.get("mintAuthority"),
                           freeze_auth=info.get("freezeAuthority"), checked=True)
                return out
            import base64
            raw = base64.b64decode(data[0])
            if len(raw) >= 82:
                mint_auth = raw[4:36].hex() if raw[0] == 1 else None
                freeze_auth = raw[50:82].hex() if raw[46] == 1 else None
                out.update(mint_auth=mint_auth, freeze_auth=freeze_auth, checked=True)
                return out
        except Exception:  # noqa: BLE001
            continue
    return out
