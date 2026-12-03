"""Build the <=3-minute demo video (1280x720 MP4) from real scan assets.

Slides are PIL-rendered (dark theme matching the product); narration uses
edge-tts when available, otherwise the video ships caption-only with a silent
track (captions are burned into every slide either way). All figures shown
come from the live scan JSON produced by tools/make_assets.py.

Run: python3 tools/make_video.py
Output: demo/long-tail-liquidity-radar-demo.mp4
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets", "screenshots")
DEMO = os.path.join(ROOT, "demo")
FRAMES = os.path.join(DEMO, "frames")
os.makedirs(FRAMES, exist_ok=True)

W, H = 1280, 720
BG = "#0f1115"
FG = "#e6e8ee"
MUTED = "#9aa3b2"
ACCENT = "#6ea8fe"
RED = "#ff8589"
GREEN = "#5fd68f"


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)
    except OSError:
        return ImageFont.load_default()


def base_slide(kicker: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 64], fill="#151922")
    draw.text((36, 18), "LONG TAIL LIQUIDITY RADAR", font=font(20, True), fill=FG)
    draw.text((36, 84), kicker, font=font(17, True), fill=ACCENT)
    draw.text((36, H - 34), "Market data by CoinGecko · Solana RPC (read-only) · Research tool — not financial advice",
              font=font(14), fill=MUTED)
    return img, draw


def caption(draw, text: str, y: int = H - 118):
    wrapped = textwrap.wrap(text, width=86)
    draw.rectangle([0, y - 10, W, H - 44], fill="#0a0c10")
    for i, line in enumerate(wrapped[:3]):
        draw.text((36, y + i * 24), line, font=font(19), fill=FG)


def text_slide(kicker, title, body_lines, cap, path, title_color=FG):
    img, draw = base_slide(kicker)
    draw.text((36, 130), title, font=font(40, True), fill=title_color)
    y = 210
    for line in body_lines:
        for wrapped in textwrap.wrap(line, width=78):
            draw.text((36, y), wrapped, font=font(23), fill=FG)
            y += 34
        y += 10
    caption(draw, cap)
    img.save(path)
    return path


def image_slide(kicker, image_path, cap, path):
    img, draw = base_slide(kicker)
    shot = Image.open(image_path).convert("RGB")
    max_w, max_h = W - 72, H - 260
    shot.thumbnail((max_w, max_h))
    x = (W - shot.width) // 2
    img.paste(shot, (x, 120))
    caption(draw, cap)
    img.save(path)
    return path


def main():
    scan = json.load(open(os.path.join(ASSETS, "scan-live.json")))
    tokens = scan["tokens"]
    traps = [t for t in tokens if t["classification"] == "TRAP"]
    depth = [t for t in tokens if t["classification"] == "MOMENTUM_WITH_DEPTH"]
    worst = max(traps, key=lambda t: t["change_h24_pct"]) if traps else tokens[0]
    best = max(depth, key=lambda t: t["total_liquidity_usd"]) if depth else tokens[0]

    scenes = []  # (image, duration, narration)
    scenes.append((text_slide(
        "SUPERTEAM x COINGECKO LONG TAIL · AI AGENTS TRACK",
        "Long Tail Liquidity Radar",
        ["An autonomous due-diligence agent for long-tail Solana tokens.",
         "It separates momentum with real exit depth from thin-liquidity traps —",
         "and proves every number it prints."],
        "Long Tail Liquidity Radar: an autonomous due-diligence agent for Solana's long tail.",
        os.path.join(FRAMES, "01.png")), 9,
        "Long Tail Liquidity Radar. An autonomous due-diligence agent for long-tail Solana tokens. "
        "It separates momentum with real exit depth from thin-liquidity traps, and proves every number it prints."))

    scenes.append((text_slide(
        "THE PROBLEM",
        f"+{worst['change_h24_pct']:,.0f}% in 24h… on ${worst['total_liquidity_usd']:,.0f} of liquidity",
        [f"Live example from today's scan: {worst['token_name']} ({worst['token_symbol']}).",
         "Price charts say 'winner'. The exit door says otherwise.",
         "Chase it, and your own sell order becomes the crash."],
        "Price charts lie. Exit depth doesn't. The radar checks both, plus mint authority.",
        os.path.join(FRAMES, "02.png"), title_color=RED), 14,
        f"Here is the problem. {worst['token_name']} is up {worst['change_h24_pct']:,.0f} percent in 24 hours, "
        f"on just {worst['total_liquidity_usd']:,.0f} dollars of pool liquidity. Price charts say winner. "
        "The exit door says otherwise."))

    scenes.append((image_slide(
        "LIVE SCAN · COINGECKO ONCHAIN POOLS + SOLANA RPC",
        os.path.join(ASSETS, "scan-live.png"),
        "One command. The agent pulls CoinGecko trending and new Solana pools, then verifies every mint on Solana RPC.",
        os.path.join(FRAMES, "03.png")), 22,
        "One command runs the whole pipeline. The agent pulls CoinGecko trending and new Solana pools, "
        "aggregates them per token, then verifies every mint directly on Solana RPC: mint authority, "
        "freeze authority, supply. Then it scores momentum against liquidity risk."))

    scenes.append((image_slide(
        "MOMENTUM vs LIQUIDITY RISK",
        os.path.join(ASSETS, "scatter-live.png"),
        f"Top-right is the trap zone. Bottom-right is momentum with depth — like {best['token_symbol']} on ${best['total_liquidity_usd']:,.0f} of liquidity.",
        os.path.join(FRAMES, "04.png")), 20,
        "Every token lands on one map. Momentum on the horizontal axis, liquidity risk on the vertical. "
        "Top right is the trap zone: moving fast on thin ice. Bottom right is momentum with depth, "
        f"like {best['token_name']} with {best['total_liquidity_usd']:,.0f} dollars of liquidity behind it."))

    scenes.append((image_slide(
        "GROUNDED BRIEFS · EVERY FIGURE CITED",
        os.path.join(ASSETS, "brief-live.png"),
        "Briefs are deterministic templates over fetched data — the agent cannot invent numbers. Each line cites its source and fetch time.",
        os.path.join(FRAMES, "05.png")), 24,
        "Each token gets a brief a human can act on. Price, liquidity, FDV stretch, churn, mint authority. "
        "Every figure carries its source and fetch time, because the briefs are deterministic templates "
        "over fetched data. This agent cannot invent numbers."))

    scenes.append((text_slide(
        "AUTONOMOUS BY DEFAULT",
        "It watches while you sleep",
        ["`python3 -m radar agent` rescans on a loop, journals every cycle,",
         "and alerts when a token changes class — e.g. WATCH -> TRAP.",
         "Dashboard + JSON API included. Wallet watch is read-only:",
         "no signing, no transactions, no custody. Ever."],
        "Autonomous rescans with change alerts. Read-only wallet checks. No trades, no keys, no custody.",
        os.path.join(FRAMES, "06.png")), 18,
        "Left running, the agent rescans on a loop, journals every cycle, and alerts when a token changes "
        "classification, for example from watch to trap. A dashboard and JSON API are built in. "
        "Wallet checks are read only. No signing, no transactions, no custody. Ever."))

    scenes.append((text_slide(
        "RUN IT IN 60 SECONDS",
        "Zero installs. Python stdlib only.",
        ["python3 -m radar demo     # offline, labelled demo data",
         "python3 -m radar scan     # live CoinGecko + Solana RPC",
         "python3 -m radar serve    # dashboard on localhost",
         "Add the free Analyst key to unlock token-info, OHLCV and megafilter."],
        "Judges: clone, run, done. The Analyst key plugs in via one environment variable.",
        os.path.join(FRAMES, "07.png")), 16,
        "Running it takes sixty seconds. Python standard library only, zero installs. "
        "Demo mode works offline. Live mode uses CoinGecko public access with a labelled fallback, "
        "and the free Analyst key unlocks token info, OHLCV and megafilter through one environment variable."))

    scenes.append((text_slide(
        "LONG TAIL LIQUIDITY RADAR",
        "Momentum is easy to fake. Depth isn't.",
        ["Research, monitoring and reporting — grounded in CoinGecko data,",
         "verified on Solana. Built for the Long Tail AI Agents track."],
        "Long Tail Liquidity Radar. Momentum is easy to fake. Depth isn't.",
        os.path.join(FRAMES, "08.png"), title_color=GREEN), 10,
        "Long Tail Liquidity Radar. Momentum is easy to fake. Depth is not. "
        "Research, monitoring and reporting, grounded in CoinGecko data and verified on Solana."))

    total = sum(d for _p, d, _n in scenes)
    print(f"scenes: {len(scenes)}, total duration: {total}s")

    # Narration via edge-tts if available
    audio_parts = []
    tts_ok = True
    for i, (_path, dur, narration) in enumerate(scenes, 1):
        out = os.path.join(FRAMES, f"narr-{i:02d}.mp3")
        result = subprocess.run(
            [sys.executable, "-m", "edge_tts", "--voice", "en-US-AriaNeural",
             "--text", narration, "--write-media", out],
            capture_output=True, text=True, timeout=120)
        if result.returncode != 0 or not os.path.exists(out):
            print(f"edge-tts unavailable for scene {i}: {result.stderr[:200]}")
            tts_ok = False
            break
        audio_parts.append((out, dur))

    segments = []
    for i, (path, dur, _n) in enumerate(scenes, 1):
        seg = os.path.join(FRAMES, f"seg-{i:02d}.mp4")
        if tts_ok:
            cmd = ["ffmpeg", "-y", "-loop", "1", "-i", path, "-i", audio_parts[i - 1][0],
                   "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac", "-b:a", "128k",
                   "-pix_fmt", "yuv420p", "-r", "30", "-t", str(dur), "-shortest", seg]
        else:
            cmd = ["ffmpeg", "-y", "-loop", "1", "-i", path, "-f", "lavfi",
                   "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                   "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac",
                   "-pix_fmt", "yuv420p", "-r", "30", "-t", str(dur), "-shortest", seg]
        subprocess.run(cmd, check=True, capture_output=True, timeout=300)
        segments.append(seg)
        print("segment", seg)

    list_path = os.path.join(FRAMES, "concat.txt")
    with open(list_path, "w") as fh:
        for seg in segments:
            fh.write(f"file '{seg}'\n")
    final = os.path.join(DEMO, "long-tail-liquidity-radar-demo.mp4")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_path,
                    "-c", "copy", final], check=True, capture_output=True, timeout=300)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", final], capture_output=True, text=True)
    print(f"FINAL: {final} duration={probe.stdout.strip()}s tts={'yes' if tts_ok else 'no (captions only)'}")

    with open(os.path.join(DEMO, "DEMO-SCRIPT.md"), "w") as fh:
        fh.write("# Demo video script — Long Tail Liquidity Radar\n\n")
        fh.write(f"Duration target: {total}s (limit 180s). Narration: {'edge-tts en-US-AriaNeural' if tts_ok else 'captions only (TTS unavailable at build time)'}.\n\n")
        t = 0
        for i, (_p, dur, narration) in enumerate(scenes, 1):
            fh.write(f"## Scene {i} ({t:02d}s–{t + dur:02d}s)\n\n{narration}\n\n")
            t += dur
        fh.write("All figures shown are from a live scan on 3 Dec 2026 (CoinGecko public + GeckoTerminal "
                 "fallback, Solana RPC mint checks) and are labelled as such in the video.\n")
    print("script written")


if __name__ == "__main__":
    main()
