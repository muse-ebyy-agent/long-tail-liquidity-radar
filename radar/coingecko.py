"""CoinGecko API client (stdlib only).

Endpoints used (all Solana-focused):
  Public/keyless OK:
    GET /onchain/networks/solana/trending_pools?include=base_token,quote_token,dex
    GET /onchain/networks/solana/new_pools?include=base_token,quote_token,dex
    GET /coins/markets?category=solana-ecosystem
    GET /coins/{id}/market_chart
    GET /search/trending
  Analyst key unlocks (401 without a key — handled gracefully):
    GET /onchain/networks/solana/tokens/{address}
    GET /onchain/networks/solana/tokens/{address}/pools
    GET /onchain/networks/solana/pools/{address}/ohlcv/{timeframe}
    GET /onchain/networks/solana/pools/megafilter

Every response is timestamped so briefs can cite exactly when data was fetched.
429s trigger exponential backoff; results are cached on disk for `cache_ttl_seconds`.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone


class CoinGeckoError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CoinGeckoClient:
    def __init__(self, config):
        self.config = config
        os.makedirs(config.cache_dir, exist_ok=True)

    # -- transport ---------------------------------------------------------
    def _cache_path(self, url: str) -> str:
        return os.path.join(self.config.cache_dir, hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")

    def get(self, path: str, params: dict | None = None, use_cache: bool = True) -> dict:
        url = self.config.coingecko_base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        cache_path = self._cache_path(url)
        if use_cache and os.path.exists(cache_path):
            age = time.time() - os.path.getmtime(cache_path)
            if age < self.config.cache_ttl_seconds:
                with open(cache_path) as fh:
                    cached = json.load(fh)
                cached["_from_cache"] = True
                return cached
        last_error = None
        for attempt in range(4):
            req = urllib.request.Request(url, headers=self.config.coingecko_headers)
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    payload = json.loads(resp.read().decode())
                payload["_fetched_at"] = _now_iso()
                payload["_source_url"] = url
                with open(cache_path, "w") as fh:
                    json.dump(payload, fh)
                return payload
            except urllib.error.HTTPError as exc:
                if exc.code == 401 and not self.config.coingecko_api_key and attempt == 0:
                    # Keyless public access intermittently returns 401 under load;
                    # one retry after a pause usually succeeds.
                    time.sleep(5)
                    continue
                if exc.code == 401:
                    raise CoinGeckoError(
                        f"401 Unauthorized for {path} — this endpoint needs a CoinGecko API key "
                        f"(the hackathon Analyst key unlocks it). Continuing with pool-level data.",
                        status=401,
                    ) from exc
                if exc.code == 429:
                    last_error = CoinGeckoError(f"429 rate limited on {path}", status=429)
                    time.sleep(2 ** attempt * 2)
                    continue
                raise CoinGeckoError(f"HTTP {exc.code} for {path}", status=exc.code) from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = CoinGeckoError(f"network error for {path}: {exc}")
                time.sleep(2 ** attempt)
        raise last_error or CoinGeckoError(f"failed to fetch {path}")

    # -- endpoints ---------------------------------------------------------
    def _gt_get(self, path: str, params: dict | None = None) -> dict:
        """GeckoTerminal public API — CoinGecko's onchain dataset, keyless.

        Used only as a fallback when the CoinGecko API returns 401/429 in
        keyless mode. Source tags in briefs name it accurately.
        """
        url = "https://api.geckoterminal.com/api/v2" + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"accept": "application/json",
                                                    "User-Agent": "long-tail-liquidity-radar/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                payload = json.loads(resp.read().decode())
        except Exception as exc:
            raise CoinGeckoError(f"GeckoTerminal fallback failed for {path}: {exc}") from exc
        payload["_fetched_at"] = _now_iso()
        payload["_source_url"] = url
        payload["_source_label"] = "CoinGecko onchain data via GeckoTerminal public API"
        return payload

    def _pools_with_fallback(self, cg_path: str, gt_path: str, params: dict) -> dict:
        try:
            payload = self.get(cg_path, params)
            payload["_source_label"] = "CoinGecko API onchain pools (Solana)"
            return payload
        except CoinGeckoError:
            if self.config.coingecko_api_key:
                raise
            return self._gt_get(gt_path, params)

    def trending_pools(self, page: int = 1) -> dict:
        return self._pools_with_fallback(
            "/onchain/networks/solana/trending_pools",
            "/networks/solana/trending_pools",
            {"include": "base_token,quote_token,dex", "page": page},
        )

    def new_pools(self, page: int = 1) -> dict:
        return self._pools_with_fallback(
            "/onchain/networks/solana/new_pools",
            "/networks/solana/new_pools",
            {"include": "base_token,quote_token,dex", "page": page},
        )

    def token_info(self, address: str) -> dict:
        return self.get(f"/onchain/networks/solana/tokens/{address}")

    def token_pools(self, address: str) -> dict:
        return self._pools_with_fallback(
            f"/onchain/networks/solana/tokens/{address}/pools",
            f"/networks/solana/tokens/{address}/pools",
            {"include": "base_token,quote_token,dex"},
        )

    def pool_ohlcv(self, pool_address: str, timeframe: str = "hour", limit: int = 48) -> dict:
        return self._pools_with_fallback(
            f"/onchain/networks/solana/pools/{pool_address}/ohlcv/{timeframe}",
            f"/networks/solana/pools/{pool_address}/ohlcv/{timeframe}",
            {"aggregate": 1, "limit": limit},
        )

    def solana_ecosystem_markets(self, per_page: int = 50) -> list:
        payload = self.get(
            "/coins/markets",
            {"vs_currency": "usd", "category": "solana-ecosystem",
             "per_page": per_page, "price_change_percentage": "1h,24h,7d"},
        )
        return payload if isinstance(payload, list) else payload.get("data", [])

    def market_chart(self, coin_id: str, days: int = 7) -> dict:
        return self.get(f"/coins/{coin_id}/market_chart", {"vs_currency": "usd", "days": days})

    def search_trending(self) -> dict:
        return self.get("/search/trending")


# -- normalisation ---------------------------------------------------------

def _f(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalise_pools(payload: dict) -> list[dict]:
    """Turn a CoinGecko onchain pools payload into flat pool records."""
    included = {item["id"]: item.get("attributes", {}) for item in payload.get("included", [])}
    pools = []
    for item in payload.get("data", []):
        attrs = item.get("attributes", {})
        rel = item.get("relationships", {})
        base_id = rel.get("base_token", {}).get("data", {}).get("id", "")
        base = included.get(base_id, {})
        dex_id = rel.get("dex", {}).get("data", {}).get("id", "")
        dex = included.get(dex_id, {})
        changes = attrs.get("price_change_percentage", {}) or {}
        volumes = attrs.get("volume_usd", {}) or {}
        txs = attrs.get("transactions", {}) or {}
        tx24 = txs.get("h24", {}) or {}
        pools.append({
            "pool_address": attrs.get("address", ""),
            "pool_name": attrs.get("name", ""),
            "dex": dex.get("name", dex_id.replace("solana_", "")),
            "token_address": base.get("address", base_id.replace("solana_", "")),
            "token_name": base.get("name", ""),
            "token_symbol": base.get("symbol", ""),
            "coingecko_coin_id": base.get("coingecko_coin_id"),
            "price_usd": _f(attrs.get("base_token_price_usd")),
            "liquidity_usd": _f(attrs.get("reserve_in_usd")),
            "fdv_usd": _f(attrs.get("fdv_usd")),
            "market_cap_usd": _f(attrs.get("market_cap_usd")),
            "volume_h1_usd": _f(volumes.get("h1")),
            "volume_h6_usd": _f(volumes.get("h6")),
            "volume_h24_usd": _f(volumes.get("h24")),
            "change_m5_pct": _f(changes.get("m5")),
            "change_h1_pct": _f(changes.get("h1")),
            "change_h6_pct": _f(changes.get("h6")),
            "change_h24_pct": _f(changes.get("h24")),
            "tx_h24_buys": int(tx24.get("buys", 0) or 0),
            "tx_h24_sells": int(tx24.get("sells", 0) or 0),
            "pool_created_at": attrs.get("pool_created_at", ""),
            "_fetched_at": payload.get("_fetched_at", ""),
            "_source": payload.get("_source_label", "CoinGecko onchain pools (Solana)"),
        })
    return pools


def aggregate_by_token(pools: list[dict]) -> list[dict]:
    """Collapse pools to one record per token, keeping the deepest pool as primary."""
    by_token: dict[str, dict] = {}
    for pool in pools:
        addr = pool["token_address"]
        if not addr:
            continue
        current = by_token.get(addr)
        if current is None:
            record = dict(pool)
            record["pool_count"] = 1
            record["total_liquidity_usd"] = pool["liquidity_usd"]
            by_token[addr] = record
        else:
            current["pool_count"] += 1
            current["total_liquidity_usd"] += pool["liquidity_usd"]
            if pool["liquidity_usd"] > current["liquidity_usd"]:
                keep = {"pool_count": current["pool_count"], "total_liquidity_usd": current["total_liquidity_usd"]}
                current.update(pool)
                current.update(keep)
    return sorted(by_token.values(), key=lambda r: r["total_liquidity_usd"], reverse=True)
