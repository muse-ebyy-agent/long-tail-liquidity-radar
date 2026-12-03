"""Bundled demo dataset for offline runs.

These are FICTIONAL sample tokens with illustrative metrics, used only when
`--demo` is passed (or RADAR_DEMO=1) so judges can exercise the full pipeline
without network access. Demo output is watermarked everywhere it appears and
is never presented as live data. Live mode is the default.
"""
from __future__ import annotations

DEMO_TOKENS = [
    {
        "pool_address": "DemoPoolDepth1111111111111111111111111111",
        "pool_name": "DEPTH / SOL", "dex": "DemoDEX",
        "token_address": "DemoDepthToken1111111111111111111111111111",
        "token_name": "Depth Sample (DEMO)", "token_symbol": "DEPTH",
        "coingecko_coin_id": None, "price_usd": 0.42,
        "liquidity_usd": 850_000.0, "total_liquidity_usd": 1_240_000.0, "pool_count": 3,
        "fdv_usd": 4_200_000.0, "market_cap_usd": 3_900_000.0,
        "volume_h1_usd": 40_000.0, "volume_h6_usd": 210_000.0, "volume_h24_usd": 620_000.0,
        "change_m5_pct": 0.4, "change_h1_pct": 2.1, "change_h6_pct": 9.4, "change_h24_pct": 28.0,
        "tx_h24_buys": 1820, "tx_h24_sells": 1410,
        "pool_created_at": "2026-10-02T00:00:00Z",
        "_fetched_at": "DEMO", "_source": "Demo fixture (not live)",
        "_mint": {"found": True, "mint_authority_active": False, "freeze_authority_active": False,
                  "supply_ui": 10_000_000, "decimals": 6, "_fetched_at": "DEMO",
                  "_source": "Demo fixture (not live)"},
    },
    {
        "pool_address": "DemoPoolTrap11111111111111111111111111111",
        "pool_name": "TRAP / SOL", "dex": "DemoDEX",
        "token_address": "DemoTrapToken11111111111111111111111111111",
        "token_name": "Trap Sample (DEMO)", "token_symbol": "TRAP",
        "coingecko_coin_id": None, "price_usd": 0.00031,
        "liquidity_usd": 6_500.0, "total_liquidity_usd": 6_500.0, "pool_count": 1,
        "fdv_usd": 2_800_000.0, "market_cap_usd": 2_800_000.0,
        "volume_h1_usd": 18_000.0, "volume_h6_usd": 61_000.0, "volume_h24_usd": 95_000.0,
        "change_m5_pct": 6.0, "change_h1_pct": 22.0, "change_h6_pct": 64.0, "change_h24_pct": 180.0,
        "tx_h24_buys": 940, "tx_h24_sells": 610,
        "pool_created_at": "2026-12-03T02:00:00Z",
        "_fetched_at": "DEMO", "_source": "Demo fixture (not live)",
        "_mint": {"found": True, "mint_authority_active": True, "mint_authority": "DemoAuthority1111111111111111111111111111",
                  "freeze_authority_active": True, "supply_ui": 9_000_000_000, "decimals": 6,
                  "_fetched_at": "DEMO", "_source": "Demo fixture (not live)"},
    },
    {
        "pool_address": "DemoPoolQuiet1111111111111111111111111111",
        "pool_name": "QUIET / USDC", "dex": "DemoDEX",
        "token_address": "DemoQuietToken1111111111111111111111111111",
        "token_name": "Quiet Sample (DEMO)", "token_symbol": "QUIET",
        "coingecko_coin_id": None, "price_usd": 1.02,
        "liquidity_usd": 210_000.0, "total_liquidity_usd": 210_000.0, "pool_count": 1,
        "fdv_usd": 1_100_000.0, "market_cap_usd": 1_050_000.0,
        "volume_h1_usd": 900.0, "volume_h6_usd": 5_200.0, "volume_h24_usd": 19_000.0,
        "change_m5_pct": 0.0, "change_h1_pct": 0.3, "change_h6_pct": -1.2, "change_h24_pct": 1.8,
        "tx_h24_buys": 120, "tx_h24_sells": 110,
        "pool_created_at": "2026-08-14T00:00:00Z",
        "_fetched_at": "DEMO", "_source": "Demo fixture (not live)",
        "_mint": {"found": True, "mint_authority_active": False, "freeze_authority_active": False,
                  "supply_ui": 1_000_000, "decimals": 6, "_fetched_at": "DEMO",
                  "_source": "Demo fixture (not live)"},
    },
    {
        "pool_address": "DemoPoolFade11111111111111111111111111111",
        "pool_name": "FADE / SOL", "dex": "DemoDEX",
        "token_address": "DemoFadeToken11111111111111111111111111111",
        "token_name": "Fade Sample (DEMO)", "token_symbol": "FADE",
        "coingecko_coin_id": None, "price_usd": 0.087,
        "liquidity_usd": 38_000.0, "total_liquidity_usd": 38_000.0, "pool_count": 1,
        "fdv_usd": 900_000.0, "market_cap_usd": 870_000.0,
        "volume_h1_usd": 3_100.0, "volume_h6_usd": 14_000.0, "volume_h24_usd": 44_000.0,
        "change_m5_pct": -1.1, "change_h1_pct": -4.0, "change_h6_pct": -12.0, "change_h24_pct": -31.0,
        "tx_h24_buys": 210, "tx_h24_sells": 520,
        "pool_created_at": "2026-11-20T00:00:00Z",
        "_fetched_at": "DEMO", "_source": "Demo fixture (not live)",
        "_mint": {"found": True, "mint_authority_active": False, "freeze_authority_active": True,
                  "supply_ui": 10_000_000, "decimals": 6, "_fetched_at": "DEMO",
                  "_source": "Demo fixture (not live)"},
    },
]
