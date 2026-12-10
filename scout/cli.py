"""Entry point CLI: python -m scout [options]"""
import argparse
import datetime as dt
import glob
import json
import os
import sys
import time

from . import gmgn, sources, telegram
from .session_server import SessionServer
from .analyzer import analyze
from .config import Config, load_dotenv
from .report import build_json, build_report
from .scorer import infer_narrative, score


def parse_args(argv):
    p = argparse.ArgumentParser(prog="scout", description="Memecoin scout: runner GMGN + analisis chart + laporan TG")
    p.add_argument("--max-mcap", type=float, help="maks market cap USD (default 10000)")
    p.add_argument("--dd-min", type=float, help="dump minimal %% dari ATH (default 70)")
    p.add_argument("--dd-max", type=float, help="dump maksimal %% dari ATH (default 90)")
    p.add_argument("--min-age-h", type=float, help="umur minimal token (jam)")
    p.add_argument("--max-age-d", type=float, help="umur maksimal token (hari)")
    p.add_argument("--min-liq", type=float, help="likuiditas pool minimal USD")
    p.add_argument("--min-vol24", type=float, help="volume 24h minimal USD")
    p.add_argument("--require-x", action="store_true", help="wajib akun X/Twitter terdeteksi")
    p.add_argument("--require-unbonded", action="store_true", help="hanya token belum bonding (pump.fun)")
    p.add_argument("--gt-budget", type=int, help="maks call GeckoTerminal (rate limit ~30/menit)")
    p.add_argument("--top", type=int, help="jumlah kandidat yang di-deep-dive")
    p.add_argument("--alert-score", type=int, help="skor minimal kirim TG (default 60)")
    p.add_argument("--out", default=None, help="folder output laporan")
    p.add_argument("--no-tg", action="store_true", help="jangan kirim Telegram walau env terisi")
    p.add_argument("--gmgn-check", action="store_true", help="cek koneksi sesi GMGN lalu keluar")
    p.add_argument("--serve", action="store_true", help="jalankan daemon: scan tiap N menit")
    p.add_argument("--supervise", action="store_true",
                   help="daemon + server sesi GMGN 1-klik (localhost) + ping refresh via Telegram")
    p.add_argument("--session-port", type=int, help="port server sesi (default 8787)")
    p.add_argument("--interval", type=int, default=120, help="interval daemon (menit), default 120")
    return p.parse_args(argv)


# ================================================================ GMGN mode
def run_gmgn(cfg: Config, args, sess: dict) -> int:
    t0 = time.time()
    exp = gmgn.jwt_expiry(sess["authorization"])
    warn = "" if exp.get("valid") else "  ⚠️ TOKEN KEDALUWARSA — ambil ulang Authorization dari browser"
    print(f"[scout] mode GMGN — token sisa {exp.get('left_min')} menit{warn}", flush=True)

    rows: dict[str, dict] = {}
    iv_stat = {}
    for iv in ("1h", "6h", "24h", "5m"):
        got = gmgn.rank_tokens(sess, iv, limit=100, max_marketcap=cfg.max_mcap or None)
        iv_stat[iv] = len(got)
        for r in got:
            addr = r.get("address")
            if addr and addr not in rows:
                rows[addr] = r
    print(f"[scout] board GMGN: {len(rows)} mint unik (per interval: {iv_stat})", flush=True)
    if not rows:
        print("[scout] board GMGN kosong — sesi ditolak/kedaluwarsa, fallback ke mode publik", flush=True)
        return None

    stats = {"gmgn": {"ok": True, "via": "sesi browser (Authorization+cookie)", "rows": len(rows),
                      "intervals": iv_stat, "jwt_left_min": exp.get("left_min")},
             "geckoterminal": {"trending": 0, "new": 0},
             "dexscreener": {"boosts": 0, "profiles": 0, "search": 0},
             "total_mints": len(rows)}

    # --- prafilter pakai data GMGN (tanpa rate limit GT)
    dropped = {"honeypot": 0, "mcap": 0, "umur": 0, "liq/vol": 0, "x": 0, "bonding": 0, "dump_window": 0}
    cands = []
    for row in rows.values():
        n = gmgn.normalize(row)
        if not n["mint"]:
            continue
        if n["honeypot"]:
            dropped["honeypot"] += 1
            continue
        if not n["mcap"] or (cfg.max_mcap and n["mcap"] > cfg.max_mcap):
            dropped["mcap"] += 1
            continue
        if n["age_h"] < cfg.min_age_h or n["age_h"] > cfg.max_age_d * 24:
            dropped["umur"] += 1
            continue
        if n["liq"] < cfg.min_liq or n["vol24"] < cfg.min_vol24:
            dropped["liq/vol"] += 1
            continue
        if cfg.require_x and not n["x"]:
            dropped["x"] += 1
            continue
        if cfg.require_unbonded and n["bonding"] != "belum":
            dropped["bonding"] += 1
            continue
        dd = n["dd_pct"]
        if dd is None or not (cfg.dd_min <= dd <= cfg.dd_max):
            dropped["dump_window"] += 1
            continue
        cands.append(n)
    print(f"[scout] lolos filter GMGN: {len(cands)} — buang: {dropped}", flush=True)

    # --- enrich token_stat untuk kandidat teratas (holder/degen/signal)
    cands.sort(key=lambda c: (c["vol24"] / max(1, c["liq"])), reverse=True)
    deep = cands[: max(1, cfg.top_deep)]
    for c in deep:
        st = gmgn.token_stat(sess, c["mint"])
        if st:
            c["holder_count"] = int(st.get("holder_count") or c.get("holder_count") or 0)
            c["degen_call"] = int(st.get("degen_call_count") or 0)
            c["signal_count"] = int(st.get("signal_count") or 0)
            # top10_rate tetap dari board (sudah dikonversi ke %)
        c["narrative"] = infer_narrative(c.get("name"), c.get("symbol"), c.get("web"))
        c["turnover"] = round((c.get("vol24") or 0) / max(1, c.get("liq") or 1), 2)
        c["shape"] = "pump&dump (GMGN ATH)" if (c.get("chg24") or 0) <= -40 else "akumulasi/rebound (GMGN ATH)"
        c["acc_score"] = round(max(0, min(100, 55 + (c.get("chg5m") or 0) + (c.get("chg1") or 0) / 2)))
        c["pumpdump_score"] = round(max(0, min(100, 40 + max(0, -(c.get("chg24") or 0)))))
        # authority dinilai lewat flag renounced GMGN (jangan double-count dgn jalur RPC)
        c["auth_checked"] = False
        c["mint_auth"] = None if c.get("renounced_mint") else "aktif"
        c["freeze_auth"] = None if c.get("renounced_freeze") else "aktif"
        score(c, cfg)

    final = [c for c in deep if c["score"] >= 45]
    final.sort(key=lambda x: x["score"], reverse=True)
    print(f"[scout] lolos skor: {len(final)}", flush=True)

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M")
    outdir = args.out or cfg.outdir
    os.makedirs(outdir, exist_ok=True)
    md = os.path.join(outdir, f"report_{stamp}.md")
    js = os.path.join(outdir, f"report_{stamp}.json")
    build_report(final, stats, cfg, md)
    build_json(final, stats, cfg, js)
    print(f"[scout] laporan: {md}", flush=True)

    if not args.no_tg and telegram.enabled(cfg):
        res = telegram.send_findings(cfg, final)
        print(f"[scout] telegram: {len(res)} alert terkirim", flush=True)
    print(f"[scout] selesai dalam {time.time()-t0:.1f}s", flush=True)
    return len(final)


# ============================================================== public mode
def run_public(cfg: Config, args) -> int:
    t0 = time.time()
    print("[scout] mode publik (GeckoTerminal + DexScreener) — GMGN tanpa sesi", flush=True)
    cands_map, stats = sources.harvest(cfg)
    stats["total_mints"] = len(cands_map)

    survivors = []
    for mint, meta in cands_map.items():
        info = sources.ds_token_info(mint)
        if not info:
            continue
        info["desc"] = meta.get("desc")
        mcap = info.get("mcap") or 0
        age_h = ((time.time() * 1000) - (info.get("created_ms") or 0)) / 3.6e6 if info.get("created_ms") else 0
        info["age_h"] = round(age_h, 1)
        if cfg.max_mcap and mcap and mcap > cfg.max_mcap:
            continue
        if age_h < cfg.min_age_h or age_h > cfg.max_age_d * 24:
            continue
        if (info.get("liq") or 0) < cfg.min_liq or (info.get("vol24") or 0) < cfg.min_vol24:
            continue
        if cfg.require_x and not info.get("x"):
            continue
        dex = (info.get("dex") or "").lower()
        info["bonding"] = "belum" if dex in ("pumpfun", "pumpfun_amm") else "sudah"
        if cfg.require_unbonded and info["bonding"] != "belum":
            continue
        survivors.append(info)
    survivors.sort(key=lambda x: ((x.get("vol24") or 0) / max(1, x.get("liq") or 1)), reverse=True)
    deep = survivors[: max(1, cfg.top_deep)]
    print(f"[scout] lolos prafilter: {len(survivors)} -> deep-dive {len(deep)}", flush=True)

    for info in deep:
        pool = None
        if cfg.gt_budget >= 2:
            pool = sources.gt_pool_for_mint(info["mint"])
            cfg.gt_budget -= 1
        candles = []
        if pool and cfg.gt_budget >= 1:
            candles = sources.gt_ohlcv(pool["id"], "day", 120)
            cfg.gt_budget -= 1
        if len(candles) < 2 and pool:
            candles = sources.gt_ohlcv(pool["id"], "hour", 300)
        info["chart"] = analyze(candles, info.get("price_usd"))
        info.update({k: info["chart"].get(k) for k in
                     ("dd_pct", "ath", "price", "runup_pct", "vol_ratio", "range_pct",
                      "acc_score", "pumpdump_score", "shape", "chg3d")})
        chk = sources.sol_mint_check(info["mint"], cfg.rpc_urls)
        info["mint_auth"] = chk.get("mint_auth")
        info["freeze_auth"] = chk.get("freeze_auth")
        info["auth_checked"] = chk.get("checked", False)
        info["narrative"] = infer_narrative(info.get("name"), info.get("symbol"), info.get("desc"))
        score(info, cfg)

    final = [c for c in deep if c.get("dd_pct") is not None and cfg.dd_min <= c["dd_pct"] <= cfg.dd_max]
    final.sort(key=lambda x: x["score"], reverse=True)

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M")
    outdir = args.out or cfg.outdir
    os.makedirs(outdir, exist_ok=True)
    md = os.path.join(outdir, f"report_{stamp}.md")
    js = os.path.join(outdir, f"report_{stamp}.json")
    build_report(final, stats, cfg, md)
    build_json(final, stats, cfg, js)
    print(f"[scout] laporan: {md} ({len(final)} token lolos)", flush=True)

    if not args.no_tg and telegram.enabled(cfg):
        res = telegram.send_findings(cfg, final)
        print(f"[scout] telegram: {len(res)} alert terkirim", flush=True)
    print(f"[scout] selesai dalam {time.time()-t0:.1f}s", flush=True)
    return len(final)


# ==================================================================== main
def main(argv=None):
    load_dotenv()
    args = parse_args(argv)
    cfg = Config()
    for flag in ("max_mcap", "dd_min", "dd_max", "min_age_h", "max_age_d",
                 "min_liq", "min_vol24", "gt_budget", "alert_score"):
        v = getattr(args, flag)
        if v is not None:
            setattr(cfg, flag, v)
    if args.top:
        cfg.top_deep = args.top
    if args.require_x:
        cfg.require_x = True
    if args.require_unbonded:
        cfg.require_unbonded = True
    cfg.clamp()

    if args.session_port:
        cfg.session_port = args.session_port

    if args.gmgn_check:
        info = gmgn.probe(cfg)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0 if info.get("ok") else 1

    def one_pass():
        sess = gmgn.load_session(cfg)
        if sess:
            exp = gmgn.jwt_expiry(sess["authorization"])
            if not exp.get("valid"):
                print(f"[scout] token GMGN sudah kedaluwarsa ({exp.get('left_min')} menit) "
                      f"— fallback ke mode publik. Ambil Authorization baru untuk mode GMGN.",
                      flush=True)
            else:
                n = run_gmgn(cfg, args, sess)
                if n is not None:
                    return n
        return run_public(cfg, args)

    if args.supervise:
        srv = SessionServer(cfg.gmgn_session_file, cfg.session_port).start()
        print(f"[scout] supervisor aktif — sesi 1-klik di {srv.url()}", flush=True)
        print(f"[scout] scan tiap {args.interval} menit · ping refresh tiap {cfg.refresh_ping_min} menit "
              f"(matikan: SCOUT_NO_PING=1)", flush=True)
        if telegram.enabled(cfg) and not cfg.no_ping:
            st = srv.status()
            telegram.send_refresh_ping(cfg, srv.url(), st.get("age_min") if st.get("has_session") else None)
            print("[scout] ping refresh pertama dikirim ke Telegram", flush=True)
        last_ping = time.time()
        while True:
            try:
                one_pass()
            except Exception as e:  # noqa: BLE001
                print("[scout] error run:", e, file=sys.stderr)
            # pengingat berkala kalau sesi mati/basi dan Telegram tersedia
            if telegram.enabled(cfg) and not cfg.no_ping:
                st = srv.status()
                need = (not st.get("has_session")) or (not st.get("exp_valid"))
                if need and time.time() - last_ping >= cfg.refresh_ping_min * 60:
                    telegram.send_refresh_ping(cfg, srv.url(), st.get("age_min"))
                    last_ping = time.time()
                    print("[scout] sesi GMGN basi — ping refresh dikirim", flush=True)
            time.sleep(args.interval * 60)
        return 0

    if args.serve:
        print(f"[scout] daemon — scan tiap {args.interval} menit")
        while True:
            try:
                one_pass()
            except Exception as e:  # noqa: BLE001
                print("[scout] error run:", e, file=sys.stderr)
            time.sleep(args.interval * 60)
    else:
        one_pass()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
