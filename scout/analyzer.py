"""Analisis chart: dump dari ATH, pola akumulasi vs pump&dump, health volume."""
from statistics import mean


def _vol(row: list[float]) -> float:
    return float(row[5]) if len(row) > 5 else 0.0


def analyze(candles: list[list[float]], current_price: float | None) -> dict:
    """candles: [[ts, o, h, l, c, v], ...] kronologis (daily ideal)."""
    m: dict = {"n": len(candles)}
    if len(candles) < 2:
        return m

    highs = [float(c[2]) for c in candles]
    closes = [float(c[4]) for c in candles]
    ath_idx = max(range(len(highs)), key=lambda i: highs[i])
    ath = highs[ath_idx]
    price = current_price or closes[-1]

    m.update(ath=ath, ath_ts=int(candles[ath_idx][0]), price=price,
             dd_pct=round(max(0.0, (ath - price) / ath * 100), 1) if ath else 0.0)

    # run-up sebelum ATH & struktur pasca-ATH
    pre = candles[: ath_idx + 1]
    post = candles[ath_idx:]
    if pre:
        first_low = float(pre[0][3]) or float(pre[0][4])
        m["runup_pct"] = round((ath - first_low) / first_low * 100, 1) if first_low else 0.0
    pre_vol = mean([_vol(c) for c in pre[-4:-1]]) if len(pre) >= 4 else (_vol(pre[-1]) if pre else 0)
    post_vol = mean([_vol(c) for c in post[-3:]]) if post else 0
    m["vol_ratio"] = round(post_vol / pre_vol, 2) if pre_vol > 0 else 1.0
    m["vol_ratio"] = min(9.9, m["vol_ratio"])

    if len(post) >= 3:
        lows = [float(c[3]) for c in post]
        highs_p = [float(c[2]) for c in post]
        m["range_pct"] = round((max(highs_p) - min(lows)) / max(1e-12, (max(highs_p) + min(lows)) / 2) * 100, 1)
        m["drift_pct"] = round((closes[-1] - ath) / ath * 100, 1)
        drops = sum(1 for a, b in zip(highs_p, highs_p[1:]) if b <= a * 1.02)
        m["lower_highs"] = round(drops / max(1, len(highs_p) - 1), 2)
    else:
        m.update(range_pct=100.0, drift_pct=round((closes[-1] - ath) / ath * 100, 1), lower_highs=0.0)

    if len(closes) >= 4:
        m["chg3d"] = round((closes[-1] - closes[-4]) / closes[-4] * 100, 1) if closes[-4] else 0.0
    else:
        m["chg3d"] = 0.0

    # ---------- skor akumulasi (0-100): vol kering + range sempit + tak jauh dari ATH
    acc = 25.0
    vr = m["vol_ratio"]
    acc += 30 if vr <= 0.5 else 16 if vr <= 0.85 else -12 if vr >= 1.6 else 4
    rng = m["range_pct"]
    acc += 22 if rng <= 40 else 10 if rng <= 65 else -6 if rng >= 110 else 2
    drift = m["drift_pct"]
    acc += 15 if drift >= -40 else 6 if drift >= -60 else -8 if drift <= -80 else 0
    acc += 8 * m["lower_highs"]
    m["acc_score"] = int(max(0, min(100, round(acc))))

    # ---------- skor pump & dump (0-100): run-up tajam lalu ambruk, vol mati
    pd_ = 20.0
    runup = m.get("runup_pct", 0)
    pd_ += 30 if runup >= 400 else 20 if runup >= 200 else 10 if runup >= 100 else 0
    pd_ += 25 if m["dd_pct"] >= 80 else 15 if m["dd_pct"] >= 70 else 0
    pd_ += 15 if vr <= 0.6 else 5 if vr <= 1.0 else -5
    pd_ += 10 if drift <= -70 else 0
    m["pumpdump_score"] = int(max(0, min(100, round(pd_))))

    m["shape"] = "akumulasi" if m["acc_score"] >= m["pumpdump_score"] else "pump&dump"
    return m
