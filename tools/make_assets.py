"""Generate README screenshots/charts from a REAL scan (live or demo).

Outputs (assets/screenshots/):
  scatter-live.png / scatter-demo.png  momentum vs liquidity-risk scatter (matplotlib)
  scan-live.png / scan-demo.png        terminal render of the actual CLI scan table
  brief-live.png                       terminal render of a real token brief (live only)

Terminal renders draw the exact text the CLI printed — no mock UI.
Run: python3 tools/make_assets.py [--demo]
"""
from __future__ import annotations

import argparse
import io
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

from radar import briefs
from radar.agent import RadarAgent
from radar.cli import _print_table
from radar.config import load_config

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "screenshots")
os.makedirs(OUT, exist_ok=True)

COLORS = {"TRAP": "#e5484d", "MOMENTUM_WITH_DEPTH": "#30a46c", "AVOID": "#8e4ec6",
          "WATCH": "#f5a524", "NEUTRAL": "#8b8d98"}


def scatter(scored, mode_label, path):
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)
    fig.patch.set_facecolor("#0f1115")
    ax.set_facecolor("#151922")
    ax.axvspan(60, 100, ymin=0.6, ymax=1.0, color="#e5484d", alpha=0.10)
    ax.axvspan(60, 100, ymin=0.0, ymax=0.4, color="#30a46c", alpha=0.10)
    ax.text(80, 93, "THIN-LIQUIDITY\nTRAP ZONE", color="#e5484d", ha="center", fontsize=9, weight="bold")
    ax.text(80, 8, "MOMENTUM\nWITH DEPTH", color="#30a46c", ha="center", fontsize=9, weight="bold")
    for t in scored:
        ax.scatter(t["momentum"], t["liquidity_risk"], s=90, color=COLORS[t["classification"]],
                   edgecolors="white", linewidths=0.6, zorder=3)
        # Escape $ so matplotlib mathtext does not choke on symbols like GTA$$$$AA.
        label = (t.get("token_symbol") or "?").replace("$", r"\$")
        ax.annotate(label, (t["momentum"], t["liquidity_risk"]),
                    fontsize=7.5, color="#e6e8ee", xytext=(4, 4), textcoords="offset points")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Momentum (CoinGecko price-change windows + trade activity)", color="#e6e8ee")
    ax.set_ylabel("Liquidity risk (pool depth, FDV stretch, churn, mint authority)", color="#e6e8ee")
    ax.set_title(f"Long Tail Liquidity Radar — {mode_label}", color="#e6e8ee", fontsize=12, weight="bold")
    ax.tick_params(colors="#9aa3b2")
    for spine in ax.spines.values():
        spine.set_color("#2b3245")
    ax.grid(color="#232733", linewidth=0.5)
    fig.tight_layout()
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("wrote", path)


def terminal_render(text: str, path: str, title: str, width_chars: int = 100):
    lines = text.rstrip("\n").split("\n")
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
        font_b = font
    char_w = 9
    line_h = 21
    pad = 22
    header_h = 40
    width = pad * 2 + char_w * width_chars
    height = header_h + pad + line_h * len(lines) + pad
    img = Image.new("RGB", (width, height), "#0f1115")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, width, header_h], fill="#151922")
    for i, c in enumerate(["#e5484d", "#f5a524", "#30a46c"]):
        draw.ellipse([16 + i * 22, 13, 30 + i * 22, 27], fill=c)
    draw.text((90, 12), title, font=font_b, fill="#e6e8ee")
    y = header_h + pad
    for line in lines:
        color = "#e6e8ee"
        if "Thin-liquidity trap" in line or "TRAP" in line:
            color = "#ff8589"
        elif "Momentum with depth" in line:
            color = "#5fd68f"
        elif "DEMO" in line:
            color = "#ffd88a"
        elif line.startswith("Mode:") or line.startswith("#"):
            color = "#6ea8fe"
        draw.text((pad, y), line[:width_chars], font=font, fill=color)
        y += line_h
    img.save(path)
    print("wrote", path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    suffix = "demo" if args.demo else "live"
    agent = RadarAgent(load_config(demo=args.demo))
    scored = agent.scan(limit=25)
    scatter(scored, agent.config.mode_label, os.path.join(OUT, f"scatter-{suffix}.png"))
    buf = io.StringIO()
    with redirect_stdout(buf):
        print(f"$ python3 -m radar {'demo' if args.demo else 'scan'}")
        print(f"Mode: {agent.config.mode_label}")
        _print_table(scored)
    terminal_render(buf.getvalue(), os.path.join(OUT, f"scan-{suffix}.png"),
                    f"Long Tail Liquidity Radar — {'demo scan' if args.demo else 'live scan'}")
    if not args.demo and scored:
        pick = next((t for t in scored if t["classification"] == "TRAP"), scored[0])
        text = briefs.token_brief(pick, agent.config.mode_label)
        terminal_render(text, os.path.join(OUT, "brief-live.png"),
                        f"Token brief — {pick.get('token_name')}", width_chars=104)
    # save scan json for the video builder
    import json
    with open(os.path.join(OUT, f"scan-{suffix}.json"), "w") as fh:
        json.dump({"mode": agent.config.mode_label, "tokens": scored}, fh, default=str)


if __name__ == "__main__":
    main()
