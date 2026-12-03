"""Agent orchestration: scan -> enrich (Solana RPC) -> score -> brief.

The agent loop (`run_agent`) rescans on an interval, appends every scan to a
JSONL journal, and records classification changes (e.g. a token entering the
TRAP zone) as alerts in the journal and the daily digest. It never trades,
signs, or moves funds — its actions are research, monitoring and reporting,
which the track explicitly welcomes.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

from . import briefs, demo_data, scoring
from .coingecko import CoinGeckoClient, CoinGeckoError, aggregate_by_token, normalise_pools
from .solana_rpc import SolanaRPC


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RadarAgent:
    def __init__(self, config):
        self.config = config
        self.cg = CoinGeckoClient(config)
        self.rpc = SolanaRPC(config.solana_rpc_urls)
        self.notes: list[str] = []

    # -- data collection ---------------------------------------------------
    def collect_tokens(self, limit: int = 25) -> list[dict]:
        if self.config.demo:
            return [dict(t) for t in demo_data.DEMO_TOKENS]
        pools: list[dict] = []
        for fetch, label in ((self.cg.trending_pools, "trending_pools"), (self.cg.new_pools, "new_pools")):
            for page in (1, 2):
                try:
                    pools.extend(normalise_pools(fetch(page=page)))
                except CoinGeckoError as exc:
                    self.notes.append(f"{label} p{page} unavailable: {exc}")
        tokens = aggregate_by_token(pools)
        if len(tokens) <= limit:
            return tokens
        # Keep the deepest tokens AND the fastest movers: sorting by liquidity
        # alone would hide the thin-liquidity traps this radar exists to flag.
        by_liquidity = tokens[: max(limit // 2, 1)]
        chosen = {t["token_address"] for t in by_liquidity}
        movers = sorted((t for t in tokens if t["token_address"] not in chosen),
                        key=lambda t: t.get("change_h24_pct", 0.0), reverse=True)
        return by_liquidity + movers[: limit - len(by_liquidity)]

    def enrich(self, token: dict) -> dict:
        """Attach Solana mint checks and, with an Analyst key, CoinGecko token info."""
        if self.config.demo:
            mint = token.pop("_mint", None)
            return scoring.score_token(token, mint)
        mint = None
        try:
            mint = self.rpc.mint_info(token["token_address"])
        except RuntimeError as exc:
            self.notes.append(f"Solana RPC mint check failed for {token['token_address']}: {exc}")
        if self.config.coingecko_api_key:
            try:
                info = self.cg.token_info(token["token_address"])
                attrs = info.get("data", {}).get("attributes", {})
                token["token_info"] = {
                    "gt_score": attrs.get("gt_score"),
                    "holders": (attrs.get("holders") or {}).get("count"),
                    "security": attrs.get("security"),
                    "_fetched_at": info.get("_fetched_at", ""),
                    "_source": "CoinGecko token info (Analyst)",
                }
            except CoinGeckoError as exc:
                self.notes.append(f"token info unavailable: {exc}")
        return scoring.score_token(token, mint)

    def scan(self, limit: int = 25) -> list[dict]:
        self.notes = []
        tokens = self.collect_tokens(limit=limit)
        scored = [self.enrich(t) for t in tokens]
        scored.sort(key=lambda t: (t["momentum"] - t["liquidity_risk"]), reverse=True)
        return scored

    def token_report(self, address: str) -> dict:
        """Single-token due diligence by mint address (track idea #1)."""
        if self.config.demo:
            for token in demo_data.DEMO_TOKENS:
                if token["token_address"] == address:
                    return self.enrich(dict(token))
            raise ValueError(f"demo token not found: {address}")
        token = None
        if True:
            try:
                payload = self.cg.token_pools(address)
                pools = normalise_pools(payload)
                aggregated = aggregate_by_token(pools)
                if aggregated:
                    token = aggregated[0]
            except CoinGeckoError as exc:
                self.notes.append(str(exc))
        if token is None:
            for candidate in self.collect_tokens(limit=60):
                if candidate["token_address"] == address:
                    token = candidate
                    break
        if token is None:
            raise ValueError(
                f"token {address} not in current CoinGecko trending/new pools. "
                "With an Analyst key the per-token pools endpoint covers any mint."
            )
        return self.enrich(token)

    def watch_wallet(self, wallet: str) -> list[dict]:
        """Read-only risk check of a wallet's SPL holdings."""
        if self.config.demo:
            raise ValueError("wallet watch needs live Solana RPC; run without --demo")
        holdings = self.rpc.wallet_holdings(wallet)
        universe = {t["token_address"]: t for t in self.collect_tokens(limit=60)}
        results = []
        for holding in holdings:
            token = universe.get(holding["mint"])
            if token:
                scored = self.enrich(dict(token))
                scored["holding_amount_ui"] = holding["amount_ui"]
                results.append(scored)
            else:
                mint = None
                try:
                    mint = self.rpc.mint_info(holding["mint"])
                except RuntimeError:
                    pass
                results.append({
                    "token_address": holding["mint"], "token_name": "(not in current radar universe)",
                    "token_symbol": "?", "holding_amount_ui": holding["amount_ui"],
                    "momentum": 0.0, "liquidity_risk": 50.0, "classification": "WATCH",
                    "classification_label": "Watch — outside radar universe", "mint": mint,
                    "momentum_reasons": [], "risk_reasons": ["no CoinGecko pool data in current scan"],
                })
        return results

    # -- outputs -------------------------------------------------------------
    def write_outputs(self, scored: list[dict], outdir: str = "briefs") -> dict:
        os.makedirs(outdir, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        digest_path = os.path.join(outdir, f"digest-{stamp}.md")
        with open(digest_path, "w") as fh:
            fh.write(briefs.daily_digest(scored, self.config.mode_label))
        token_paths = []
        for token in scored:
            safe = "".join(c if c.isalnum() else "-" for c in (token.get("token_symbol") or "token"))
            path = os.path.join(outdir, f"{safe}-{token['token_address'][:8]}-{stamp}.md")
            with open(path, "w") as fh:
                fh.write(briefs.token_brief(token, self.config.mode_label))
            token_paths.append(path)
        return {"digest": digest_path, "token_briefs": token_paths}

    def run_agent(self, interval_seconds: int = 3600, cycles: int | None = None,
                  journal_path: str = "briefs/agent-journal.jsonl", outdir: str = "briefs") -> None:
        """Autonomous loop: rescan, journal, alert on classification changes."""
        os.makedirs(os.path.dirname(journal_path) or ".", exist_ok=True)
        previous: dict[str, str] = {}
        cycle = 0
        while cycles is None or cycle < cycles:
            cycle += 1
            scored = self.scan()
            alerts = []
            for token in scored:
                addr = token["token_address"]
                old = previous.get(addr)
                if old and old != token["classification"]:
                    alerts.append({
                        "token": token.get("token_symbol"), "mint": addr,
                        "from": old, "to": token["classification"], "at": _now(),
                    })
                previous[addr] = token["classification"]
            entry = {
                "at": _now(), "cycle": cycle, "mode": self.config.mode_label,
                "tokens_scanned": len(scored),
                "classifications": {t["token_address"]: t["classification"] for t in scored},
                "alerts": alerts, "notes": self.notes,
            }
            with open(journal_path, "a") as fh:
                fh.write(json.dumps(entry) + "\n")
            self.write_outputs(scored, outdir=outdir)
            print(f"[{_now()}] cycle {cycle}: {len(scored)} tokens, {len(alerts)} alert(s)")
            for alert in alerts:
                print(f"  ALERT {alert['token']}: {alert['from']} -> {alert['to']}")
            if cycles is not None and cycle >= cycles:
                break
            time.sleep(interval_seconds)
