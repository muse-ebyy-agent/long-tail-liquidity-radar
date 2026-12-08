# Long Tail Liquidity Radar

**An autonomous due-diligence agent for long-tail Solana tokens.** It scans CoinGecko's
onchain pool data, verifies every token's mint on Solana RPC, scores *momentum vs
liquidity risk*, and writes grounded briefs where every figure cites its source — so a
token pumping +400% on $3,000 of liquidity gets flagged as a trap, not hyped as a winner.

Built during the Superteam × CoinGecko **Long Tail** hackathon (AI Agents track), 1–15 Dec 2026.
Everything in this repo was built from 1 Dec 2026 onwards.

![Momentum vs liquidity risk scatter from a live scan](assets/screenshots/scatter-live.png)

## Why

Long-tail Solana tokens move violently on almost no depth. Price charts alone lie: a
+180% day means nothing if the entire exit door is $6,500 wide and the mint authority
can still print supply. Retail traders and other agents need a fast, honest answer to
three questions: *Is it moving? Can I get out? Can the supply rug me?* This agent
answers all three from data, on a loop, without ever touching funds.

## What it does

| Command | What happens |
|---|---|
| `python3 -m radar scan` | One autonomous scan: CoinGecko trending + new Solana pools → per-token Solana RPC mint checks → momentum/risk scoring → daily digest + per-token briefs in `briefs/` |
| `python3 -m radar token <MINT>` | Single-token due-diligence memo (price, liquidity, FDV stretch, churn, mint/freeze authority, supply) with every figure sourced |
| `python3 -m radar watch <WALLET>` | Read-only risk check of a wallet's SPL holdings (no signing, no transactions) |
| `python3 -m radar agent` | Autonomous loop: rescans on an interval, journals every cycle to `briefs/agent-journal.jsonl`, alerts when a token changes classification (e.g. enters the TRAP zone) |
| `python3 -m radar serve` | Dashboard at `http://127.0.0.1:8765` — radar table, token pages with OHLCV sparklines, wallet watch, JSON API at `/api/scan.json` |
| `python3 -m radar demo` | Offline demo on a fictional, clearly-labelled dataset (no network needed) |

Classifications: **Momentum with depth** (moving, real exit depth) · **Thin-liquidity
trap** (momentum ≥ 60, risk ≥ 60) · **Watch** · **Avoid** (risk ≥ 75) · **Neutral**.

![Live scan output](assets/screenshots/scan-live.png)

![Token due-diligence brief](assets/screenshots/brief-live.png)

## Quickstart (60 seconds, zero installs)

Requires Python 3.10+. **No pip installs** — standard library only.

```bash
git clone <this-repo>
cd long-tail-liquidity-radar

# Offline demo (fictional data, watermarked):
python3 -m radar demo

# Live scan (CoinGecko public access + GeckoTerminal fallback, keyless):
python3 -m radar scan

# Dashboard:
python3 -m radar serve   # http://127.0.0.1:8765

# Tests:
python3 -m unittest discover -s tests -v
```

### Unlock the full CoinGecko API (Analyst key)

Hackathon builders claim a complimentary Analyst key via the access form on the
[Superteam listing](https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/)
(by 12 Dec, 23:59 UTC). Then:

```bash
export COINGECKO_API_KEY=<your-key>
export COINGECKO_PLAN=analyst
python3 -m radar scan
```

With a key, the agent uses `pro-api.coingecko.com` directly and unlocks token-info
(security/holder data), per-token pools, OHLCV and megafilter endpoints at Analyst
rate limits. Without a key it still runs live: CoinGecko public endpoints first, with
CoinGecko's onchain dataset via the GeckoTerminal public API as a labelled fallback
when keyless calls return 401/429. Source tags in every brief name the exact feed and
fetch time either way. See `.env.example`. **Never commit a real key.**

## How CoinGecko API is used

CoinGecko data is the product's core — every score and brief is computed from it:

- **Onchain pools (Solana network):** `GET /onchain/networks/solana/trending_pools` and
  `/new_pools` (with `include=base_token,quote_token,dex`) supply price, pool reserves
  (`reserve_in_usd` = liquidity), FDV, market cap, volume windows (1h/6h/24h),
  price-change windows (5m/1h/6h/24h), buy/sell transaction counts and pool age.
  These feed both scores directly.
- **Per-token pools:** `GET /onchain/networks/solana/tokens/{address}/pools` powers the
  single-token due-diligence memo for any mint.
- **OHLCV:** `GET /onchain/networks/solana/pools/{address}/ohlcv/hour` renders the
  dashboard sparklines.
- **Token info (Analyst):** `GET /onchain/networks/solana/tokens/{address}` adds
  security/holder context when a key is present.
- **Markets & charts:** `/coins/markets?category=solana-ecosystem` and
  `/coins/{id}/market_chart` provide category context and 7-day charts for listed coins.
- **Attribution:** "Market data by CoinGecko" with a link appears in the dashboard
  footer and in every generated brief, per the CoinGecko attribution guide.

Scoring is transparent and reproducible (`radar/scoring.py`): momentum blends the
1h/6h/24h change windows with 24h trade activity and buy share; liquidity risk blends
log-scaled pool depth, FDV/liquidity stretch, volume/liquidity churn, pool age, and
Solana authority state. Briefs are deterministic templates — the agent cannot invent
numbers, which is deliberate: every figure carries `[source · fetched <time>]`.

## How Solana is used

- **On-chain mint verification (read-only JSON-RPC):** for every token the agent calls
  `getAccountInfo` on the mint and parses the SPL mint layout — mint authority active
  or revoked (+25 risk), freeze authority (+10), supply and decimals. Token-2022 mints
  are detected via the owner program.
- **Wallet watchlist:** `getTokenAccountsByOwner` lists a pasted wallet's SPL holdings
  and risk-checks each one. No wallet connection, no signing, no transactions — the
  agent holds no keys and cannot move funds.
- **Deep links:** briefs link to Solscan (token page) and Jupiter (token page) for
  human follow-up.
- **Resilience:** multiple public RPC endpoints with retry/fallback
  (`SOLANA_RPC_URLS`); RPC failures degrade to an explicit agent note, never to
  fabricated data.

## Architecture

```
CoinGecko API ──┐
(onchain pools, │   ┌──────────────┐   ┌──────────────┐   ┌────────────────┐
 OHLCV, markets)├──▶│  collect +   │──▶│ Solana RPC   │──▶│ momentum vs    │
GeckoTerminal ──┘   │  aggregate   │   │ mint checks  │   │ liquidity risk │
(fallback)          └──────────────┘   └──────────────┘   └───────┬────────┘
                                                                  │
                              ┌──────────────────┬────────────────┤
                              ▼                  ▼                ▼
                        grounded briefs    daily digest    dashboard + JSON API
                        (briefs/*.md)      (briefs/*.md)   (stdlib http.server)
```

- `radar/coingecko.py` — API client: key tiers (public/demo/Analyst), disk cache,
  429 backoff, GeckoTerminal fallback, pool normalisation/aggregation.
- `radar/solana_rpc.py` — read-only RPC: mint parsing, wallet holdings, multi-endpoint fallback.
- `radar/scoring.py` — momentum + liquidity-risk scores with reason strings.
- `radar/briefs.py` — grounded memo/digest generator (every figure cited).
- `radar/agent.py` — scan orchestration + autonomous loop with journal and change alerts.
- `radar/server.py` — dashboard (stdlib `http.server`, inline SVG sparklines).
- `radar/demo_data.py` — fictional offline fixtures, watermarked as DEMO everywhere.
- `tests/` — 14 unit tests (scoring, mint parsing, brief grounding, demo watermarking).

## Honest limitations

- Keyless CoinGecko onchain calls intermittently return 401 under load; the
  GeckoTerminal fallback covers pool/OHLCV data, but token-info security/holder
  fields need the Analyst key.
- Scores are heuristics over pool aggregates, not a full audit: holder concentration,
  LP lock status and contract behaviour beyond mint/freeze authority are out of scope.
- This is a research and monitoring tool. It places no trades and is not financial advice.

## Screenshots

Live scans on 3, 5 and 8 Dec 2026 (CoinGecko data + Solana RPC mint checks;
screenshots below are from the 8 Dec run).
The 5 Dec scan ran on the complimentary Analyst key
(`COINGECKO_PLAN=analyst`, pro-api.coingecko.com): it flagged P=NIS at +2,563%
on $59,756 liquidity and So Did Jesus at +2,226% on $61,245 as thin-liquidity
traps, while ACT (+25.0%, $982,985 liquidity) scored momentum-with-depth.
The 8 Dec scan (keyless public path, the same one judges get with zero setup)
scanned 25 tokens and flagged 13 thin-liquidity traps — including Justice For
Poppy at +1,507.7% on $44.9k liquidity and CATECOIN ($CAT) at +326.2% on
$5.6k — with zero momentum-with-depth movers that day.
Fresh samples: `examples/sample-digest-live-2026-12-08.md` and
`examples/sample-token-brief-live-2026-12-08.md` (5 Dec Analyst samples kept
alongside).

![Momentum vs risk](assets/screenshots/scatter-live.png)
![Scan table](assets/screenshots/scan-live.png)
![Token brief](assets/screenshots/brief-live.png)

Offline demo mode (fictional data, watermarked):

![Demo scan](assets/screenshots/scan-demo.png)

## License

MIT. Market data by CoinGecko. Built for the Long Tail hackathon, Dec 2026.
