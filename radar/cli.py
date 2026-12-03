"""Command-line interface.

  python3 -m radar scan              one autonomous scan + briefs to briefs/
  python3 -m radar token <MINT>      single-token due-diligence memo
  python3 -m radar watch <WALLET>    read-only holdings risk check
  python3 -m radar agent             autonomous loop (rescan + journal + alerts)
  python3 -m radar serve             dashboard at http://127.0.0.1:8765
  python3 -m radar demo              offline demo scan (fictional sample data)

Add --demo to any command to force the labelled offline dataset.
Set COINGECKO_API_KEY + COINGECKO_PLAN=analyst to unlock token-info/OHLCV.
"""
from __future__ import annotations

import argparse
import sys

from . import briefs
from .agent import RadarAgent
from .config import load_config
from .server import serve


def _print_table(scored: list[dict]) -> None:
    print(f"{'TOKEN':<28} {'VERDICT':<24} {'MOM':>4} {'RISK':>5} {'LIQUIDITY':>12} {'24H':>8}")
    print("-" * 96)
    for t in scored:
        name = f"{t.get('token_symbol') or '?'} {t.get('token_name') or ''}"[:27]
        print(f"{name:<28} {t['classification_label']:<24} {t['momentum']:>4.0f} "
              f"{t['liquidity_risk']:>5.0f} ${t.get('total_liquidity_usd', 0):>11,.0f} "
              f"{t.get('change_h24_pct', 0):>+7.1f}%")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="radar", description="Long Tail Liquidity Radar")
    parser.add_argument("--demo", action="store_true", help="force labelled offline demo dataset")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="run one scan and write briefs")
    p_scan.add_argument("--limit", type=int, default=25)
    p_scan.add_argument("--outdir", default="briefs")

    p_token = sub.add_parser("token", help="due-diligence memo for one mint")
    p_token.add_argument("mint")

    p_watch = sub.add_parser("watch", help="read-only wallet holdings risk check")
    p_watch.add_argument("wallet")

    p_agent = sub.add_parser("agent", help="autonomous rescan loop with journal + alerts")
    p_agent.add_argument("--interval", type=int, default=3600, help="seconds between scans")
    p_agent.add_argument("--cycles", type=int, default=None, help="stop after N cycles (default: run forever)")
    p_agent.add_argument("--outdir", default="briefs")

    p_serve = sub.add_parser("serve", help="start the dashboard")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)

    sub.add_parser("demo", help="offline demo scan")

    args = parser.parse_args(argv)
    demo = args.demo or args.command == "demo"
    config = load_config(demo=demo)
    agent = RadarAgent(config)
    print(f"Mode: {config.mode_label}")

    try:
        if args.command in ("scan", "demo"):
            scored = agent.scan(limit=getattr(args, "limit", 25))
            _print_table(scored)
            outdir = getattr(args, "outdir", "briefs")
            outputs = agent.write_outputs(scored, outdir=outdir)
            print(f"\nDigest: {outputs['digest']}")
            print(f"Token briefs: {len(outputs['token_briefs'])} written to {outdir}/")
            for note in agent.notes:
                print(f"note: {note}")
        elif args.command == "token":
            scored = agent.token_report(args.mint)
            print(briefs.token_brief(scored, config.mode_label))
        elif args.command == "watch":
            results = agent.watch_wallet(args.wallet)
            if not results:
                print("No non-zero SPL token balances found for that wallet.")
            for t in results:
                print(f"{t.get('token_symbol') or '?':<10} balance {t.get('holding_amount_ui', 0):,.4f}  "
                      f"verdict: {t['classification_label']}  risk {t['liquidity_risk']:.0f}")
        elif args.command == "agent":
            agent.run_agent(interval_seconds=args.interval, cycles=args.cycles, outdir=args.outdir)
        elif args.command == "serve":
            serve(agent, host=args.host, port=args.port)
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
