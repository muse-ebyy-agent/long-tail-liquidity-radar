"""Transparent momentum-vs-liquidity-risk scoring.

Two 0-100 scores per token:

Momentum — how hard the token is moving, from CoinGecko price-change windows
and 24h transaction activity. 50 is neutral; strong positive windows push
toward 100, sharp drops toward 0.

Liquidity Risk — how dangerous it would be to chase that move. Built from
pool depth (reserve_in_usd), FDV/liquidity stretch, volume/liquidity wash
suspicion, pool age, and Solana mint/freeze authority state. Higher = riskier.

Classification:
  TRAP                momentum >= 60 and risk >= 60  (moving fast on thin ice)
  MOMENTUM_WITH_DEPTH momentum >= 60 and risk < 40   (moving, with real depth)
  AVOID               risk >= 75
  WATCH               momentum >= 45 or 40 <= risk < 75
  NEUTRAL             everything else

Every score ships with human-readable reasons carrying the exact figures, so
briefs stay grounded in the fetched data. This is a research heuristic, not
financial advice and not a buy/sell signal.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def _change_score(pct: float, cap: float) -> float:
    return _clamp(50.0 + 50.0 * pct / cap)


def _pool_age_hours(created_at: str) -> float | None:
    if not created_at:
        return None
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - created).total_seconds() / 3600.0
    except ValueError:
        return None


def momentum_score(token: dict) -> tuple[float, list[str]]:
    reasons = []
    h24 = _change_score(token.get("change_h24_pct", 0.0), 100.0)
    h6 = _change_score(token.get("change_h6_pct", 0.0), 50.0)
    h1 = _change_score(token.get("change_h1_pct", 0.0), 25.0)
    buys = token.get("tx_h24_buys", 0)
    sells = token.get("tx_h24_sells", 0)
    tx_total = buys + sells
    activity = _clamp(math.log10(tx_total + 1) / 3.0 * 100.0) if tx_total else 0.0
    if tx_total:
        buy_share = buys / tx_total
        activity = _clamp(activity * (0.7 + 0.6 * buy_share))
        reasons.append(f"{tx_total} trades in 24h ({buys} buys / {sells} sells)")
    score = 0.40 * h24 + 0.30 * h6 + 0.15 * h1 + 0.15 * activity
    reasons.append(
        f"price change 1h {token.get('change_h1_pct', 0.0):+.1f}%, "
        f"6h {token.get('change_h6_pct', 0.0):+.1f}%, 24h {token.get('change_h24_pct', 0.0):+.1f}%"
    )
    return round(_clamp(score), 1), reasons


def liquidity_risk_score(token: dict, mint: dict | None = None) -> tuple[float, list[str]]:
    reasons = []
    liquidity = token.get("total_liquidity_usd") or token.get("liquidity_usd", 0.0)
    fdv = token.get("fdv_usd", 0.0)
    volume24 = token.get("volume_h24_usd", 0.0)

    if liquidity <= 0:
        base = 100.0
        reasons.append("no measurable pool liquidity")
    else:
        base = _clamp(100.0 - math.log10(liquidity / 1000.0) / 3.0 * 100.0)
        reasons.append(f"pool liquidity ${liquidity:,.0f} across {token.get('pool_count', 1)} pool(s)")

    score = base
    if liquidity > 0 and fdv > 0:
        ratio = fdv / liquidity
        if ratio > 50:
            score += 20
            reasons.append(f"FDV/liquidity stretch {ratio:.0f}x — valuation far ahead of exit depth")
        elif ratio > 20:
            score += 12
            reasons.append(f"FDV/liquidity stretch {ratio:.0f}x")
        elif ratio > 10:
            score += 6
            reasons.append(f"FDV/liquidity stretch {ratio:.0f}x")

    if liquidity > 0 and volume24 > 0:
        wash = volume24 / liquidity
        if wash > 3:
            score += 15
            reasons.append(f"24h volume is {wash:.1f}x liquidity — possible wash/churn, treat momentum with suspicion")
        elif wash > 1.5:
            score += 8
            reasons.append(f"24h volume is {wash:.1f}x liquidity — heavy churn")

    age = _pool_age_hours(token.get("pool_created_at", ""))
    if age is not None:
        if age < 6:
            score += 15
            reasons.append(f"deepest pool is only {age:.1f}h old")
        elif age < 24:
            score += 10
            reasons.append(f"deepest pool is {age:.0f}h old")
        elif age < 24 * 7:
            score += 5
            reasons.append(f"deepest pool is {age / 24:.1f} days old")

    buys = token.get("tx_h24_buys", 0)
    sells = token.get("tx_h24_sells", 0)
    if buys and sells > buys * 1.5 and token.get("change_h24_pct", 0.0) < 0:
        score += 5
        reasons.append("sells dominate while price falls — exit pressure")

    if mint and mint.get("found"):
        if mint.get("mint_authority_active"):
            score += 25
            reasons.append("mint authority is STILL ACTIVE — supply can be inflated by the authority holder")
        else:
            reasons.append("mint authority revoked")
        if mint.get("freeze_authority_active"):
            score += 10
            reasons.append("freeze authority active — accounts can be frozen")
    elif mint is not None:
        reasons.append("mint account not found on Solana RPC — verify the address")

    return round(_clamp(score), 1), reasons


def classify(momentum: float, risk: float) -> str:
    if momentum >= 60 and risk >= 60:
        return "TRAP"
    if risk >= 75:
        return "AVOID"
    if momentum >= 60 and risk < 40:
        return "MOMENTUM_WITH_DEPTH"
    if momentum >= 45 or risk >= 40:
        return "WATCH"
    return "NEUTRAL"


CLASS_LABELS = {
    "TRAP": "Thin-liquidity trap",
    "MOMENTUM_WITH_DEPTH": "Momentum with depth",
    "AVOID": "Avoid — extreme liquidity risk",
    "WATCH": "Watch",
    "NEUTRAL": "Neutral",
}


def score_token(token: dict, mint: dict | None = None) -> dict:
    momentum, momentum_reasons = momentum_score(token)
    risk, risk_reasons = liquidity_risk_score(token, mint)
    classification = classify(momentum, risk)
    return {
        **token,
        "momentum": momentum,
        "liquidity_risk": risk,
        "classification": classification,
        "classification_label": CLASS_LABELS[classification],
        "momentum_reasons": momentum_reasons,
        "risk_reasons": risk_reasons,
        "mint": mint,
    }
