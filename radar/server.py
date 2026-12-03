"""Dashboard server (stdlib http.server — zero installs for judges).

Routes:
  /                     radar table (momentum vs liquidity risk)
  /token/<mint>         per-token due-diligence page with grounded brief
  /watch?wallet=<addr>  read-only wallet holdings risk check (no signing)
  /api/scan.json        machine-readable scan (for other agents / MCP-style use)

CoinGecko attribution is shown wherever CoinGecko data appears, per the
CoinGecko attribution guide. Demo mode shows a persistent banner.
"""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from . import briefs

CLASS_COLORS = {
    "TRAP": "#e5484d", "MOMENTUM_WITH_DEPTH": "#30a46c", "AVOID": "#8e4ec6",
    "WATCH": "#f5a524", "NEUTRAL": "#8b8d98",
}

CSS = """
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#0f1115;color:#e6e8ee}
header{padding:20px 28px;border-bottom:1px solid #232733}
h1{margin:0 0 4px;font-size:22px} .sub{color:#9aa3b2;font-size:13px}
main{padding:20px 28px;max-width:1100px;margin:0 auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:8px 10px;border-bottom:1px solid #232733;text-align:left;vertical-align:top}
th{color:#9aa3b2;font-weight:600}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;color:#fff}
.meter{height:8px;background:#232733;border-radius:4px;overflow:hidden;min-width:90px}
.meter>div{height:100%}
.banner{background:#5b3a00;color:#ffd88a;padding:10px 28px;font-size:13px}
.card{background:#151922;border:1px solid #232733;border-radius:10px;padding:16px 18px;margin:14px 0}
pre{white-space:pre-wrap;font-size:13px;line-height:1.5}
a{color:#6ea8fe} footer{padding:18px 28px;color:#9aa3b2;font-size:12px;border-top:1px solid #232733}
input[type=text]{background:#151922;color:#e6e8ee;border:1px solid #2b3245;border-radius:6px;padding:8px 10px;width:420px;max-width:90%}
button{background:#2456c8;color:#fff;border:0;border-radius:6px;padding:8px 14px;cursor:pointer}
.pos{color:#30a46c}.neg{color:#e5484d}.small{font-size:12px;color:#9aa3b2}
"""


def _usd(value: float) -> str:
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}k"
    return f"${value:,.2f}"


def _meter(value: float, color: str) -> str:
    return f'<div class="meter"><div style="width:{value:.0f}%;background:{color}"></div></div>'


def _sparkline(points: list[float], width: int = 260, height: int = 56) -> str:
    if len(points) < 2:
        return '<span class="small">no chart series available</span>'
    lo, hi = min(points), max(points)
    span = (hi - lo) or 1.0
    step = width / (len(points) - 1)
    coords = " ".join(f"{i * step:.1f},{height - 4 - (p - lo) / span * (height - 8):.1f}" for i, p in enumerate(points))
    color = "#30a46c" if points[-1] >= points[0] else "#e5484d"
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{coords}"/></svg>')


def _change_bars(token: dict) -> str:
    windows = [("5m", token.get("change_m5_pct", 0.0)), ("1h", token.get("change_h1_pct", 0.0)),
               ("6h", token.get("change_h6_pct", 0.0)), ("24h", token.get("change_h24_pct", 0.0))]
    cells = []
    for label, pct in windows:
        cls = "pos" if pct >= 0 else "neg"
        cells.append(f'<div><div class="small">{label}</div><div class="{cls}">{pct:+.1f}%</div></div>')
    return ('<div style="display:flex;gap:18px">' + "".join(cells) +
            '</div><div class="small">Price-change windows from CoinGecko pool data. '
            'Set an Analyst key for OHLCV charts.</div>')


class RadarHandler(BaseHTTPRequestHandler):
    agent = None  # set by serve()
    _scan_cache: list | None = None

    def log_message(self, *args):  # quiet
        pass

    def _scan(self):
        if RadarHandler._scan_cache is None:
            RadarHandler._scan_cache = self.agent.scan()
        return RadarHandler._scan_cache

    def _page(self, title: str, body: str) -> bytes:
        config = self.agent.config
        banner = ""
        if config.demo:
            banner = '<div class="banner">DEMO MODE — fictional sample data for offline testing. Not live market data.</div>'
        page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>{CSS}</style></head><body>
<header><h1>Long Tail Liquidity Radar</h1>
<div class="sub">Autonomous due-diligence agent for long-tail Solana tokens · {html.escape(config.mode_label)}</div></header>
{banner}<main>{body}</main>
<footer>Market data by <a href="https://www.coingecko.com">CoinGecko</a> · On-chain checks via Solana JSON-RPC (read-only) ·
Research tool only — not financial advice. This agent never trades or signs transactions.</footer>
</body></html>"""
        return page.encode()

    def _send(self, body: bytes, content_type: str = "text/html; charset=utf-8"):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/":
                self._send(self._page("Long Tail Liquidity Radar", self._home()))
            elif path.startswith("/token/"):
                mint = unquote(path[len("/token/"):])
                self._send(self._page("Token brief", self._token(mint)))
            elif path == "/watch":
                wallet = parse_qs(parsed.query).get("wallet", [""])[0]
                self._send(self._page("Wallet watch", self._watch(wallet)))
            elif path == "/api/scan.json":
                payload = {"mode": self.agent.config.mode_label, "tokens": self._scan()}
                self._send(json.dumps(payload, default=str).encode(), "application/json")
            elif path == "/refresh":
                RadarHandler._scan_cache = None
                self._send(self._page("Refreshed", '<p>Scan cache cleared. <a href="/">Back to radar</a></p>'))
            else:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"not found")
        except Exception as exc:  # keep the demo server alive and honest
            self._send(self._page("Error", f'<div class="card"><h2>Something failed</h2><pre>{html.escape(str(exc))}</pre>'
                                           '<p>The agent reports failures instead of fabricating data. '
                                           'Check network access or run with --demo.</p></div>'))

    def _home(self) -> str:
        scored = self._scan()
        rows = []
        for t in scored:
            color = CLASS_COLORS[t["classification"]]
            change = t.get("change_h24_pct", 0.0)
            cls = "pos" if change >= 0 else "neg"
            rows.append(f"""<tr>
<td><a href="/token/{t['token_address']}">{html.escape(t.get('token_name') or '?')}</a>
<div class="small">{html.escape(t.get('token_symbol') or '')} · {t['token_address'][:6]}…{t['token_address'][-4:]}</div></td>
<td><span class="badge" style="background:{color}">{html.escape(t['classification_label'])}</span></td>
<td>{t['momentum']:.0f}{_meter(t['momentum'], '#6ea8fe')}</td>
<td>{t['liquidity_risk']:.0f}{_meter(t['liquidity_risk'], color)}</td>
<td>{_usd(t.get('total_liquidity_usd', 0))}<div class="small">{t.get('pool_count', 1)} pool(s)</div></td>
<td class="{cls}">{change:+.1f}%</td>
<td>{_usd(t.get('volume_h24_usd', 0))}</td></tr>""")
        notes = ""
        if self.agent.notes:
            notes = '<div class="card"><h3>Agent notes (degraded inputs)</h3><pre>' + \
                    html.escape("\n".join(self.agent.notes)) + "</pre></div>"
        return f"""<p>The agent scans CoinGecko trending + new Solana pools, checks each mint on Solana RPC
(mint/freeze authority, supply), then scores <b>momentum vs liquidity risk</b> so fast movers on thin ice
get flagged as traps instead of hype. Every figure in a brief cites its source.</p>
<form action="/watch" method="get"><input type="text" name="wallet" placeholder="Paste a Solana wallet address (read-only check)">
<button type="submit">Check holdings risk</button></form>
<p class="small"><a href="/refresh">Rescan now</a> · <a href="/api/scan.json">JSON API</a></p>
<table><tr><th>Token</th><th>Verdict</th><th>Momentum</th><th>Liquidity risk</th><th>Liquidity</th><th>24h</th><th>Volume 24h</th></tr>
{''.join(rows)}</table>{notes}"""

    def _token(self, mint: str) -> str:
        scored = None
        for t in self._scan():
            if t["token_address"] == mint:
                scored = t
                break
        if scored is None:
            scored = self.agent.token_report(mint)
        chart = _change_bars(scored)
        if not self.agent.config.demo:
            try:
                ohlcv = self.agent.cg.pool_ohlcv(scored["pool_address"], "hour", 48)
                rows = ohlcv.get("data", {}).get("attributes", {}).get("ohlcv_list", [])
                points = [r[4] for r in reversed(rows)]  # close prices, oldest first
                if len(points) >= 2:
                    src = ohlcv.get("_source_label", "CoinGecko API")
                    chart = _sparkline(points) + f'<div class="small">48h hourly close · {src}</div>'
            except Exception:
                pass
            coin_id = scored.get("coingecko_coin_id")
            if coin_id and "hourly close" not in chart:
                try:
                    chart_data = self.agent.cg.market_chart(coin_id, days=7)
                    points = [p[1] for p in chart_data.get("prices", [])]
                    if points:
                        chart = _sparkline(points) + '<div class="small">7d price · CoinGecko market_chart</div>'
                except Exception:
                    pass
        brief_text = briefs.token_brief(scored, self.agent.config.mode_label)
        return f"""<p><a href="/">← Back to radar</a></p>
<div class="card"><h2>{html.escape(scored.get('token_name') or '?')} ({html.escape(scored.get('token_symbol') or '')})</h2>
<p><span class="badge" style="background:{CLASS_COLORS[scored['classification']]}">{html.escape(scored['classification_label'])}</span>
momentum {scored['momentum']:.0f}/100 · liquidity risk {scored['liquidity_risk']:.0f}/100</p>
{chart}
<p class="small">Mint <code>{mint}</code> · <a href="https://solscan.io/token/{mint}">Solscan</a> ·
<a href="https://jup.ag/tokens/{mint}">Jupiter</a></p></div>
<div class="card"><h3>Grounded brief</h3><pre>{html.escape(brief_text)}</pre></div>"""

    def _watch(self, wallet: str) -> str:
        if not wallet:
            return '<p><a href="/">← Back</a></p><p>Paste a wallet address on the home page.</p>'
        results = self.agent.watch_wallet(wallet)
        if not results:
            return f'<p><a href="/">← Back</a></p><p>No non-zero SPL token balances found for <code>{html.escape(wallet)}</code> via Solana RPC.</p>'
        rows = []
        for t in results:
            color = CLASS_COLORS.get(t["classification"], "#8b8d98")
            rows.append(f"""<tr><td>{html.escape(t.get('token_name') or '?')}<div class="small">{t['token_address'][:6]}…</div></td>
<td>{t.get('holding_amount_ui', 0):,.4f}</td>
<td><span class="badge" style="background:{color}">{html.escape(t['classification_label'])}</span></td>
<td>{t['liquidity_risk']:.0f}</td></tr>""")
        return f"""<p><a href="/">← Back to radar</a></p>
<h2>Holdings risk check</h2><p class="small">Wallet <code>{html.escape(wallet)}</code> · read-only via Solana RPC
getTokenAccountsByOwner · no signing, no transactions.</p>
<table><tr><th>Token</th><th>Balance</th><th>Verdict</th><th>Liquidity risk</th></tr>{''.join(rows)}</table>"""


def serve(agent, host: str = "127.0.0.1", port: int = 8765) -> None:
    RadarHandler.agent = agent
    RadarHandler._scan_cache = None
    server = ThreadingHTTPServer((host, port), RadarHandler)
    print(f"Long Tail Liquidity Radar dashboard: http://{host}:{port}  ({agent.config.mode_label})")
    print("Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
