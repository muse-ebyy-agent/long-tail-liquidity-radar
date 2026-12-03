"""Configuration from environment. No secrets are ever hard-coded or committed.

CoinGecko access tiers:
  - public (no key): keyless access to trending/new pools, markets, search.
    Rate-limited; token-info / OHLCV / megafilter return 401.
  - demo key  (COINGECKO_PLAN=demo):    x-cg-demo-api-key on api.coingecko.com
  - analyst/pro key (COINGECKO_PLAN=analyst|pro): x-cg-pro-api-key on pro-api.coingecko.com
    The hackathon's complimentary Analyst key plugs in here and unlocks the
    token-info, per-token pools, OHLCV and megafilter endpoints.

If no key is set the agent still runs live in public mode; `--demo` forces the
bundled, clearly-labelled demo dataset for offline use.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_RPC_URLS = [
    "https://api.mainnet-beta.solana.com",
    "https://solana-rpc.publicnode.com",
]


@dataclass
class Config:
    coingecko_api_key: str = ""
    coingecko_plan: str = "public"  # public | demo | analyst | pro
    solana_rpc_urls: list = field(default_factory=lambda: list(DEFAULT_RPC_URLS))
    cache_dir: str = ".radar-cache"
    cache_ttl_seconds: int = 120
    demo: bool = False

    @property
    def coingecko_base(self) -> str:
        if self.coingecko_plan in ("analyst", "pro"):
            return "https://pro-api.coingecko.com/api/v3"
        return "https://api.coingecko.com/api/v3"

    @property
    def coingecko_headers(self) -> dict:
        headers = {"accept": "application/json", "User-Agent": "long-tail-liquidity-radar/1.0"}
        if self.coingecko_api_key:
            if self.coingecko_plan in ("analyst", "pro"):
                headers["x-cg-pro-api-key"] = self.coingecko_api_key
            else:
                headers["x-cg-demo-api-key"] = self.coingecko_api_key
        return headers

    @property
    def mode_label(self) -> str:
        if self.demo:
            return "DEMO DATA (offline fixtures — not live)"
        if self.coingecko_api_key:
            return f"LIVE · CoinGecko {self.coingecko_plan} key"
        return "LIVE · CoinGecko public (keyless) + GeckoTerminal fallback"


def load_config(demo: bool = False) -> Config:
    rpc_env = os.environ.get("SOLANA_RPC_URLS", "").strip()
    rpc_urls = [u.strip() for u in rpc_env.split(",") if u.strip()] or list(DEFAULT_RPC_URLS)
    return Config(
        coingecko_api_key=os.environ.get("COINGECKO_API_KEY", "").strip(),
        coingecko_plan=os.environ.get("COINGECKO_PLAN", "public").strip().lower() or "public",
        solana_rpc_urls=rpc_urls,
        cache_dir=os.environ.get("RADAR_CACHE_DIR", ".radar-cache"),
        demo=demo or os.environ.get("RADAR_DEMO", "").strip() in ("1", "true", "yes"),
    )
