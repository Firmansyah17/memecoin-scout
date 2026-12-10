"""Konfigurasi scanner (env + CLI override)."""
import os
from dataclasses import dataclass, field


def _envf(name: str, default: float) -> float:
    try:
        return float(os.environ[name])
    except (KeyError, ValueError):
        return default


def _envi(name: str, default: int) -> int:
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


def load_dotenv(path: str = ".env") -> None:
    """Parser .env sederhana (tanpa dependency)."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            os.environ.setdefault(k, v)


@dataclass
class Config:
    # --- filter permintaan user ---
    max_mcap: float = _envf("SCOUT_MAX_MCAP", 10_000)      # max market cap USD
    dd_min: float = _envf("SCOUT_DD_MIN", 70.0)            # dump minimal (% dari ATH)
    dd_max: float = _envf("SCOUT_DD_MAX", 90.0)            # dump maksimal (% dari ATH)
    # --- filter kualitas ---
    min_age_h: float = _envf("SCOUT_MIN_AGE_H", 4.0)       # harus sudah "hidup" sekian jam
    max_age_d: float = _envf("SCOUT_MAX_AGE_D", 30.0)      # jangan fossil
    min_liq: float = _envf("SCOUT_MIN_LIQ", 1_500)         # likuiditas pool min USD
    min_vol24: float = _envf("SCOUT_MIN_VOL24", 500)       # volume 24h min USD
    require_x: bool = bool(_envi("SCOUT_REQUIRE_X", 0))    # wajib ada X/Twitter

    # --- budget & output ---
    chain: str = "solana"
    gt_budget: int = _envi("SCOUT_GT_BUDGET", 26)          # max call GeckoTerminal per scan (free tier 30/menit)
    top_deep: int = _envi("SCOUT_TOP_DEEP", 10)            # kandidat yang di-deep-dive
    alert_score: int = _envi("SCOUT_ALERT_SCORE", 60)      # skor minimal untuk kirim Telegram
    outdir: str = os.environ.get("SCOUT_OUTDIR", ".")

    # --- integrations ---
    tg_token: str = os.environ.get("TG_BOT_TOKEN", "")
    tg_chat: str = os.environ.get("TG_CHAT_ID", "")
    gmgn_cookie: str = os.environ.get("GMGN_COOKIE", "")
    gmgn_auth: str = os.environ.get("GMGN_AUTH", "")      # "Bearer eyJ..." dari header request GMGN
    gmgn_ua: str = os.environ.get("GMGN_UA", "")
    gmgn_session_file: str = os.environ.get("GMGN_SESSION_FILE", "gmgn_session.json")
    require_unbonded: bool = bool(_envi("SCOUT_REQUIRE_UNBONDED", 0))
    refresh_ping_min: int = _envi("SCOUT_REFRESH_PING_MIN", 20)   # kirim pengingat refresh sesi tiap N menit
    no_ping: bool = bool(_envi("SCOUT_NO_PING", 0))
    session_port: int = _envi("SCOUT_SESSION_PORT", 8787)
    max_honeypot: bool = True                             # selalu buang is_honeypot=1

    rpc_urls: list = field(default_factory=lambda: [
        os.environ.get("SOL_RPC_URL", "https://api.mainnet-beta.solana.com"),
        "https://solana-rpc.publicnode.com",
    ])

    def clamp(self) -> "Config":
        if self.dd_max < self.dd_min:
            self.dd_min, self.dd_max = self.dd_max, self.dd_min
        self.gt_budget = max(4, min(28, self.gt_budget))
        return self
