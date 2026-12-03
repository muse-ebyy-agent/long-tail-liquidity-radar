# Demo video script — Long Tail Liquidity Radar

Duration target: 133s (limit 180s). Narration: captions only (TTS unavailable at build time).

## Scene 1 (00s–09s)

Long Tail Liquidity Radar. An autonomous due-diligence agent for long-tail Solana tokens. It separates momentum with real exit depth from thin-liquidity traps, and proves every number it prints.

## Scene 2 (09s–23s)

Here is the problem. Jellykit is up 1,978 percent in 24 hours, on just 70,716 dollars of pool liquidity. Price charts say winner. The exit door says otherwise.

## Scene 3 (23s–45s)

One command runs the whole pipeline. The agent pulls CoinGecko trending and new Solana pools, aggregates them per token, then verifies every mint directly on Solana RPC: mint authority, freeze authority, supply. Then it scores momentum against liquidity risk.

## Scene 4 (45s–65s)

Every token lands on one map. Momentum on the horizontal axis, liquidity risk on the vertical. Top right is the trap zone: moving fast on thin ice. Bottom right is momentum with depth, like STONK with 2,800,842 dollars of liquidity behind it.

## Scene 5 (65s–89s)

Each token gets a brief a human can act on. Price, liquidity, FDV stretch, churn, mint authority. Every figure carries its source and fetch time, because the briefs are deterministic templates over fetched data. This agent cannot invent numbers.

## Scene 6 (89s–107s)

Left running, the agent rescans on a loop, journals every cycle, and alerts when a token changes classification, for example from watch to trap. A dashboard and JSON API are built in. Wallet checks are read only. No signing, no transactions, no custody. Ever.

## Scene 7 (107s–123s)

Running it takes sixty seconds. Python standard library only, zero installs. Demo mode works offline. Live mode uses CoinGecko public access with a labelled fallback, and the free Analyst key unlocks token info, OHLCV and megafilter through one environment variable.

## Scene 8 (123s–133s)

Long Tail Liquidity Radar. Momentum is easy to fake. Depth is not. Research, monitoring and reporting, grounded in CoinGecko data and verified on Solana.

All figures shown are from a live scan on 3 Dec 2026 (CoinGecko public + GeckoTerminal fallback, Solana RPC mint checks) and are labelled as such in the video.
