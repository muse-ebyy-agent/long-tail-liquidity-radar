"""Grounded brief generator.

Every figure in a brief carries its source and fetch time. The generator is
deterministic and template-based on purpose: it cannot invent numbers, which
is exactly what the AI Agents track asks for ("every number traceable to data
rather than invented"). An optional LLM rewrite hook is documented in the
README but is off by default and never required.
"""
from __future__ import annotations

from datetime import datetime, timezone


def _usd(value: float) -> str:
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}k"
    return f"${value:,.2f}"


def _price(value: float) -> str:
    if value == 0:
        return "$0"
    if value < 0.01:
        return f"${value:.6f}"
    return f"${value:,.4f}"


def token_brief(scored: dict, mode_label: str) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    name = scored.get("token_name") or "Unknown token"
    symbol = scored.get("token_symbol") or "?"
    mint = scored.get("token_address", "")
    cg_src = f"[{scored.get('_source', 'CoinGecko onchain pools')} · fetched {scored.get('_fetched_at', 'n/a')}]"
    lines = [
        f"# {name} ({symbol}) — Liquidity Radar brief",
        "",
        f"- Mint: `{mint}`",
        f"- Generated: {now} · Mode: {mode_label}",
        f"- Verdict: **{scored['classification_label']}** "
        f"(momentum {scored['momentum']:.0f}/100 · liquidity risk {scored['liquidity_risk']:.0f}/100)",
        "",
        "## What the data says",
        "",
        f"- Price {_price(scored.get('price_usd', 0.0))} on the deepest pool "
        f"({scored.get('pool_name', '')} via {scored.get('dex', '')}). {cg_src}",
        f"- Pool liquidity {_usd(scored.get('total_liquidity_usd', 0.0))} across "
        f"{scored.get('pool_count', 1)} tracked pool(s); FDV {_usd(scored.get('fdv_usd', 0.0))}; "
        f"24h volume {_usd(scored.get('volume_h24_usd', 0.0))}. {cg_src}",
    ]
    for reason in scored.get("momentum_reasons", []):
        lines.append(f"- Momentum: {reason}. {cg_src}")
    for reason in scored.get("risk_reasons", []):
        lines.append(f"- Risk: {reason}. {cg_src}")
    mint_info = scored.get("mint")
    if mint_info:
        rpc_src = f"[Solana RPC getAccountInfo · fetched {mint_info.get('_fetched_at', 'n/a')}]"
        if mint_info.get("found"):
            lines.append(
                f"- On-chain mint check: supply {mint_info.get('supply_ui', 0):,.0f} "
                f"({mint_info.get('decimals', 0)} decimals); mint authority "
                f"{'ACTIVE (' + str(mint_info.get('mint_authority')) + ')' if mint_info.get('mint_authority_active') else 'revoked'}; "
                f"freeze authority {'active' if mint_info.get('freeze_authority_active') else 'revoked'}. {rpc_src}"
            )
        else:
            lines.append(f"- On-chain mint check: account not found. {rpc_src}")
    lines += [
        "",
        "## What would change this view",
        "",
        "- Liquidity depth rising well into six figures (USD) with the mint authority revoked would cut the risk score sharply.",
        "- Volume-to-liquidity falling back under 1.5x would clear the churn flag.",
        "- A second deep pool (another DEX) would reduce single-pool concentration risk.",
        "",
        "## Links (read-only)",
        "",
        f"- Solscan: https://solscan.io/token/{mint}",
        f"- Jupiter: https://jup.ag/tokens/{mint}",
    ]
    if scored.get("coingecko_coin_id"):
        lines.append(f"- CoinGecko: https://www.coingecko.com/en/coins/{scored['coingecko_coin_id']}")
    lines += [
        "",
        "---",
        "Market data by CoinGecko. On-chain data via Solana JSON-RPC (read-only).",
        "Research tool only — not financial advice. No trades are placed by this agent.",
    ]
    return "\n".join(lines) + "\n"


def daily_digest(scored_tokens: list[dict], mode_label: str) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    traps = [t for t in scored_tokens if t["classification"] == "TRAP"]
    depth = [t for t in scored_tokens if t["classification"] == "MOMENTUM_WITH_DEPTH"]
    avoid = [t for t in scored_tokens if t["classification"] == "AVOID"]
    lines = [
        f"# Long Tail Liquidity Radar — daily brief ({now})",
        "",
        f"Mode: {mode_label} · Tokens scanned: {len(scored_tokens)}",
        "",
        f"## Momentum with depth ({len(depth)})",
        "",
    ]
    for t in depth:
        lines.append(
            f"- **{t.get('token_name')} ({t.get('token_symbol')})** — momentum {t['momentum']:.0f}, "
            f"risk {t['liquidity_risk']:.0f}, liquidity {_usd(t.get('total_liquidity_usd', 0))}, "
            f"24h {t.get('change_h24_pct', 0):+.1f}% [{t.get('_source', 'CoinGecko onchain pools')} · fetched {t.get('_fetched_at', 'n/a')}]"
        )
    if not depth:
        lines.append("- None today. The radar found no mover with real depth behind it.")
    lines += ["", f"## Thin-liquidity traps ({len(traps)}) — moving fast, exit is thin", ""]
    for t in traps:
        lines.append(
            f"- **{t.get('token_name')} ({t.get('token_symbol')})** — momentum {t['momentum']:.0f}, "
            f"risk {t['liquidity_risk']:.0f}, liquidity {_usd(t.get('total_liquidity_usd', 0))}, "
            f"24h {t.get('change_h24_pct', 0):+.1f}% [{t.get('_source', 'CoinGecko onchain pools')} · fetched {t.get('_fetched_at', 'n/a')}]"
        )
    if not traps:
        lines.append("- None flagged.")
    lines += ["", f"## Avoid ({len(avoid)})", ""]
    for t in avoid:
        lines.append(
            f"- **{t.get('token_name')} ({t.get('token_symbol')})** — risk {t['liquidity_risk']:.0f}, "
            f"liquidity {_usd(t.get('total_liquidity_usd', 0))} [{t.get('_source', 'CoinGecko onchain pools')} · fetched {t.get('_fetched_at', 'n/a')}]"
        )
    if not avoid:
        lines.append("- None flagged.")
    lines += [
        "",
        "---",
        "Market data by CoinGecko. On-chain checks via Solana JSON-RPC (read-only).",
        "Research tool only — not financial advice.",
    ]
    return "\n".join(lines) + "\n"
