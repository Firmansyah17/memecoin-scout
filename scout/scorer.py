"""Skoring akhir + inferensi narasi dari simbol/nama (+ deskripsi DexScreener)."""
import re

# kamus narasi ringan -> cukup untuk memberi label, bukan menilai masuk/buruk
_TAGS = {
    "animal": r"\b(dog|doge|inu|shib|cat|kitty|pepe|frog|frogg|bonk|wif|hat|bear|bull|ape|monkey|gorilla|hippo|moo|duck|penguin|panda|tiger|fish|whale|shark|crab|sloth|otter|ferret|capy|bird|owl|crow|raven|hamster|mouse|rat|pig|chicken|goat|sheep|lamb|fox|wolf|bunny|rabbit|pet)\b",
    "ai": r"\b(ai|agi|gpt|agent|agents|neural|llm|robot|bot|bots|deepseek|grok|claude|gemini|openai|machine|sentient)\b",
    "meta_ai": r"\b(truth|terminal|eliza|virtuals|ai16z|swarm)\b",
    "culture": r"\b(cult|war|peace|love|hate|meme|dank|wojak|chad|npc|based|ratio|gigachad|virgin)\b",
    "tech": r"\b(quantum|solar|space|rocket|mars|moon|star|galaxy|neon|cyber|matrix|glitch|cloud|storm|lava|fire|ice|volt|gpu|cpu|chip|satoshi|bitcoin|eth|sol)\b",
    "finance": r"\b(bank|finance|yield|vault|gold|silver|dollar|euro|yen|stock|bond|dao|fund|hedge|capital|money|rich|cash)\b",
    "viral": r"\b(trump|musk|elon|biden|obama|putin|kanye|drake|taylor|rihanna|ronaldo|messi|selena|bieber)\b",
    "vice": r"\b(beer|wine|whisky|vodka|weed|420|sexy|hot|porn|sniff|fart|poop|butt|drug|acid|mushroom|shroom)\b",
    "food": r"\b(pizza|burger|taco|sushi|ramen|noodle|coffee|tea|milk|cake|cookie|candy|choco|banana|apple|melon|bean|rice|bread|cheese|donut|cola)\b",
    "lore": r"\b(god|gods|demon|angel|satan|hell|heaven|spirit|ghost|zombie|vampire|dragon|unicorn|wizard|magic|knight|king|queen|prince|hero|villain|myth|legend|ancient|oracle|prophet|ritual|occult)\b",
    "meta": r"\b(cto|community|takeover|revival|reverse|comeback|relaunch|jelly|orca|xstocks|stocks)\b",
}

_TAG_LABEL = {
    "animal": "Animal meta", "ai": "AI meta", "meta_ai": "AI meta", "culture": "Meme culture",
    "tech": "Tech/space", "finance": "Finance lore", "viral": "Viral/celebrity",
    "vice": "Vice/degen humor", "food": "Food meta", "lore": "Mythology/lore",
    "meta": "Community takeover / CTO",
}

_BAD_HARD = r"\b(rug|scam|ponzi|honeypot|liquidity drain)\b"


def infer_narrative(name: str | None, symbol: str | None, description: str | None = "") -> dict:
    text = " ".join(x for x in (name, symbol) if x).lower()
    desc = (description or "").lower()
    tags = []
    for tag, rx in _TAGS.items():
        if re.search(rx, text):
            label = _TAG_LABEL.get(tag, tag)
            if label not in tags:
                tags.append(label)
    # narasi dari deskripsi boost/profil juga dihitung
    extra = []
    for tag, rx in _TAGS.items():
        if re.search(rx, desc):
            label = _TAG_LABEL.get(tag, tag)
            if label not in tags and label not in extra:
                extra.append(label)
    out = {"tags": (tags + extra)[:3] or ["Generic meme"],
           "has_story": len(desc) > 60,
           "red_flag": bool(re.search(_BAD_HARD, text + " " + desc))}
    t = out["tags"]
    if out["has_story"] and t[0] != "Generic meme":
        out["label"] = f"{t[0]} + lore komunitas berjalan"
    else:
        out["label"] = t[0]
    return out


def score(c: dict, cfg) -> dict:
    """c = gabungan DS info + chart + on-chain. Mengembalikan dict skor & alasan."""
    s = 0.0
    why, flags = [], []

    # ------- 1) Sosial media (max 19) — "akun X ada"
    x_ok, has_tg, has_web = bool(c.get("x")), bool(c.get("tg")), bool(c.get("web"))
    if x_ok:
        if "/status/" in (c.get("x") or ""):
            s += 5
            flags.append("X = link tweet, bukan akun resmi")
        else:
            s += 12
            why.append("akun X ada")
    else:
        flags.append("X tidak terdeteksi")
    if has_tg:
        s += 4
        why.append("TG ada")
    if has_web:
        s += 3
        why.append("website ada")

    # ------- 2) Aktivitas komunitas/trading (bisa minus: pasar mati)
    liq = c.get("liq") or 0
    vol24 = c.get("vol24") or 0
    ratio = (vol24 / liq) if liq else 0.0
    c["turnover"] = round(ratio, 2)
    if ratio >= 1.5:
        s += 13
        why.append(f"turnover {ratio:.1f}x — pasar aktif")
    elif ratio >= 0.5:
        s += 9
        why.append(f"turnover {ratio:.1f}x — masih hidup")
    elif ratio >= 0.15:
        s += 4
    else:
        s -= 15
        flags.append(f"volume nyaris mati (turnover {ratio:.2f}x)")
    if liq >= 4000:
        s += 6
        why.append(f"likuiditas ${liq:,.0f}")
    elif liq >= cfg.min_liq:
        s += 4
    if vol24 >= 3000:
        s += 4
    elif vol24 >= cfg.min_vol24:
        s += 2

    # ------- 3) Keselamatan dasar (max 15)
    if c.get("auth_checked"):
        if c.get("mint_auth") is None and c.get("freeze_auth") is None:
            s += 15
            why.append("mint & freeze revoke")
        else:
            s += 3
            flags.append("authority belum revoke")
    else:
        s += 6

    # ------- 4) Dump dari ATH dalam window (max 15)
    dd = c.get("dd_pct")
    if dd is not None and cfg.dd_min <= dd <= cfg.dd_max:
        center = (cfg.dd_min + cfg.dd_max) / 2
        s += 15 - min(7, abs(dd - center) / 2.5)
        why.append(f"dump {dd:.0f}% dari ATH — pas window {cfg.dd_min:.0f}–{cfg.dd_max:.0f}%")
    elif dd is not None and dd > cfg.dd_max:
        s += 4
        flags.append(f"dump {dd:.0f}% (> {cfg.dd_max:.0f}% — terlalu dalam)")

    # ------- 5) Struktur chart (max 25) — akumulasi atau pola pump&dump
    acc = c.get("acc_score") or 0
    pd_ = c.get("pumpdump_score") or 0
    struct = max(acc, pd_)
    credit = struct if ratio >= 0.15 else min(struct, 55)
    s += credit * 0.25
    c["struct_score"] = struct
    if acc >= 55 and acc >= pd_:
        why.append(f"chart akumulasi diam di dasar (acc {acc})")
        c["shape"] = "akumulasi"
    elif pd_ >= 55:
        why.append(f"pola pump&dump klasik (pd {pd_})")
        c["shape"] = "pump&dump"
    else:
        c["shape"] = "akumulasi" if acc >= pd_ else "pump&dump"

    # ------- 6) Narasi (max 11)
    nar = c.get("narrative") or {}
    if nar.get("tags") and nar["tags"] != ["Generic meme"]:
        s += 7
    else:
        s += 2
    if nar.get("has_story"):
        s += 4
    if nar.get("red_flag"):
        s -= 15
        flags.append("deskripsi berbau scam")

    # ------- 7) Momentum pemulihan ("chart naik 3 hari terakhir")
    chg3d = c.get("chg3d")
    if chg3d is not None:
        if chg3d >= 20:
            s += 5
            why.append(f"momentum 3 hari +{chg3d:.0f}%")
        elif chg3d <= -20:
            s -= 3

    # ------- 8) Sanity + bonus kecil
    mcap = c.get("mcap") or 0
    dex = (c.get("dex") or "")
    if mcap and liq and mcap < liq * 0.8 and dex.startswith(("pump_amm", "raydium", "meteora", "orca")):
        s -= 3
        flags.append("mcap < likuiditas — data perlu dicek")
    age_h = c.get("age_h") or 0
    if 24 <= age_h <= 24 * 14:
        s += 3
    if x_ok and has_tg and has_web:
        s += 2
    if c.get("bonding") == "belum":
        s += 2
        why.append("belum bonding (masih di pump.fun)")

    # ------- 9) Sinyal GMGN (kalau tersedia)
    if c.get("holder_count") is not None:
        h = c["holder_count"]
        if h >= 150:
            s += 8; why.append(f"{h} holder")
        elif h >= 60:
            s += 5; why.append(f"{h} holder")
        elif h >= 25:
            s += 2
        elif h < 10:
            s -= 6; flags.append(f"hanya {h} holder")
    if c.get("smart_degen"):
        if c["smart_degen"] >= 5:
            s += 5; why.append(f"{c['smart_degen']} smart money")
        else:
            s += 2
    if c.get("visiting"):
        if c["visiting"] >= 15:
            s += 2; why.append(f"{c['visiting']} visitor (komunitas aktif)")
    if c.get("cto"):
        s += 5; why.append("CTO — diambil alih komunitas")
    if c.get("creator_close"):
        s += 3; why.append("dev sudah close posisi")
    else:
        if c.get("creator_token_status") == "creator_hold" or c.get("dev_hold", 0) > 3:
            s -= 6; flags.append("dev masih pegang token")
    if not c.get("auth_checked") and c.get("holder_count") is not None:
        # authority hanya dinilai SEKALI: via RPC (auth_checked) atau via GMGN
        if c.get("renounced_mint") and c.get("renounced_freeze"):
            s += 6; why.append("mint+freeze renounced (GMGN)")
        else:
            s -= 4; flags.append("authority belum renounced (GMGN)")
    if c.get("twitter_dup"):
        s -= 8; flags.append("handle X duplikat/lama dipakai token lain")
    if (c.get("twitter_del_posts") or 0) >= 3:
        s -= 3; flags.append("banyak post X dihapus (akun di-clean-up)")
    t10 = c.get("top10_rate") or 0
    if t10 >= 35:
        s -= 5; flags.append(f"top10 holder {t10:.0f}% — konsentrasi tinggi")
    elif 0 < t10 <= 20:
        s += 3; why.append(f"top10 {t10:.0f}% (cukup tersebar)")
    br = c.get("bundler_rate") or 0
    if br >= 25:
        s -= 5; flags.append(f"bundler {br:.0f}%")
    if c.get("rug_ratio"):
        s -= min(10, c["rug_ratio"] / 5); flags.append(f"rug_ratio {c['rug_ratio']:.0f}%")
    if c.get("honeypot"):
        s = 0; flags.append("HONEYPOT — dibuang")
    if c.get("sell_tax", 0) > 5 or c.get("buy_tax", 0) > 5:
        s -= 5; flags.append(f"tax jual {c.get('sell_tax',0):.0f}% / beli {c.get('buy_tax',0):.0f}%")
    c["score"] = int(max(0, min(100, round(s))))
    c["why"] = why
    c["flags"] = flags
    return c
