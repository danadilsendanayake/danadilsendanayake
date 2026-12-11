#!/usr/bin/env python3
"""Render every image in the profile README from one set of design tokens.

Each asset gets a light and a dark SVG; README.md picks one with <picture>.

    python tools/build_assets.py                 # static assets (+ activity if GITHUB_TOKEN is set)
    python tools/build_assets.py --sample DIR    # also write a fake activity chart into DIR, for previews

Standard library only. The daily workflow (.github/workflows/activity.yml) reruns this
with a token, so the activity card stays current; the other files come out byte-identical.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = "danadilsendanayake"
ASSETS = Path(__file__).resolve().parent.parent / "assets"

FONT = ("-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'SF Pro Text', 'Segoe UI', "
        "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif")

THEMES = {
    "light": dict(card="#f5f5f7", text="#1d1d1f", sub="#6e6e73", hair="#d2d2d7",
                  accent="#0071e3", chip="#ffffff", g1="#0071e3", g2="#8e44ec", g3="#e3366c",
                  live="#28a745"),
    "dark": dict(card="#161618", text="#f5f5f7", sub="#a1a1a6", hair="#38383d",
                 accent="#2997ff", chip="#2c2c2e", g1="#2997ff", g2="#a970ff", g3="#ff5c8a",
                 live="#32d74b"),
}

W = 840          # full-width card
HALF = 412       # half-width card (two side by side)


# --------------------------------------------------------------------------- primitives

def svg(w: int, h: int, body: str, label: str, extra_style: str = "", gap: int = 0) -> str:
    h += gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{escape(label)}" font-family="{escape(FONT)}">\n'
        f"<style>text{{font-kerning:normal}}"
        f"@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}{extra_style}</style>\n"
        f"{body}\n</svg>\n"
    )


def card(w: int, h: int, t: dict, r: int = 28) -> str:
    return f'<rect width="{w}" height="{h}" rx="{r}" fill="{t["card"]}"/>'


def text(x, y, s, size, fill, weight=400, anchor="start", ls=None, extra="") -> str:
    ls = ls if ls is not None else (-0.022 * size if size >= 24 else -0.01 * size)
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}" letter-spacing="{ls:.2f}" {extra}>{escape(s)}</text>')


def wrap(s: str, size: float, width: float) -> list[str]:
    """Greedy word wrap using an average glyph width (good enough for system sans)."""
    limit = max(int(width / (size * 0.53)), 8)
    lines, cur = [], ""
    for word in s.split():
        if cur and len(cur) + 1 + len(word) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + ([cur] if cur else [])


def para(x, y, s, size, fill, width, lh=1.38, weight=400) -> tuple[str, float]:
    out = []
    for i, line in enumerate(wrap(s, size, width)):
        out.append(text(x, y + i * size * lh, line, size, fill, weight))
    return "\n".join(out), y + (len(out) - 1) * size * lh


def stat(x, y, big, small, t, width, big_size=34, color=None) -> str:
    s = [text(x, y, big, big_size, color or t["text"], 700)]
    body, _ = para(x, y + 24, small, 13, t["sub"], width, lh=1.35)
    return "\n".join(s + [body])


def eyebrow(x, y, s, t) -> str:
    return text(x, y, s, 13, t["accent"], 600, ls=0.2)


# --------------------------------------------------------------------------- assets

def hero(t: dict, theme: str) -> str:
    h = 380
    grad = (f'<linearGradient id="g" x1="0" x2="1" y1="0" y2="0">'
            f'<stop offset="0" stop-color="{t["g1"]}"/><stop offset=".55" stop-color="{t["g2"]}"/>'
            f'<stop offset="1" stop-color="{t["g3"]}"/></linearGradient>')
    blur = '<filter id="b" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="60"/></filter>'
    clip = f'<clipPath id="c"><rect width="{W}" height="{h}" rx="28"/></clipPath>'
    glow_op = 0.22 if theme == "light" else 0.30
    body = [
        f"<defs>{grad}{blur}{clip}</defs>",
        card(W, h, t),
        f'<g clip-path="url(#c)"><g class="glow" filter="url(#b)" opacity="{glow_op}">'
        f'<circle cx="640" cy="90" r="130" fill="{t["g1"]}"/>'
        f'<circle cx="760" cy="230" r="120" fill="{t["g2"]}"/>'
        f'<circle cx="560" cy="300" r="100" fill="{t["g3"]}"/></g></g>',
        eyebrow(56, 84, "MACHINE LEARNING  ·  COMPUTER VISION  ·  SYSTEMS", t),
        text(56, 150, "Dananji Sendanayake", 54, t["text"], 700),
        text(56, 210, "Models that know", 40, "url(#g)", 700),
        text(56, 258, "when they're wrong.", 40, "url(#g)", 700),
    ]
    sub, _ = para(56, 300, "I build ML that ships to real people, and tells them "
                  "how sure it is.", 17, t["sub"], 680)
    body.append(sub)
    # availability pill
    body += [
        f'<rect x="56" y="330" width="176" height="30" rx="15" fill="{t["chip"]}" '
        f'stroke="{t["hair"]}" stroke-width="1"/>',
        f'<circle cx="74" cy="345" r="4" fill="{t["live"]}"><animate attributeName="opacity" '
        f'values="1;.35;1" dur="2.4s" repeatCount="indefinite"/></circle>',
        text(86, 350, "Open to internships", 13, t["text"], 600),
    ]
    style = (".glow{animation:drift 14s ease-in-out infinite;transform-origin:660px 200px}"
             "@keyframes drift{0%,100%{transform:translate(0,0) scale(1)}"
             "50%{transform:translate(-40px,18px) scale(1.08)}}")
    return svg(W, h, "\n".join(body), "Dananji Sendanayake. Models that know when they're wrong. "
               "I build machine learning that ships to real people, and tells them how sure it is. "
               "Open to internships.", style, gap=16)


def button(label: str, t: dict, primary: bool = False, w: int = 150) -> str:
    h = 44
    if primary:
        body = (f'<rect width="{w}" height="{h}" rx="22" fill="{t["accent"]}"/>'
                + text(w / 2, 28, label, 15, "#ffffff", 600, "middle"))
    else:
        body = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="21.5" fill="{t["chip"]}" '
                f'stroke="{t["hair"]}"/>' + text(w / 2, 28, label, 15, t["accent"], 600, "middle"))
    return svg(w, h, body, label)


def section(title: str, subtitle: str, t: dict) -> str:
    h = 96
    body = [text(8, 50, title, 34, t["text"], 700)]
    if subtitle:
        body.append(text(8, 80, subtitle, 17, t["sub"]))
    return svg(W, h, "\n".join(body), f"{title} {subtitle}")


def sarungal(t: dict, theme: str) -> str:
    h = 430
    body = [card(W, h, t),
            eyebrow(48, 64, "LIVE  ·  SARUNGAL.WEBSITE", t),
            text(48, 112, "Sarungal", 44, t["text"], 700)]
    p, _ = para(48, 148, "Which university course can I actually get into? Forecasts for "
                "every course and district, with honest odds.", 17, t["sub"], 380)
    body.append(p)
    body.append(text(48, 236, "Python  ·  pdfplumber  ·  PyMuPDF  ·  offline PWA  ·  English / සිංහල",
                     13, t["sub"], 500))

    # fan chart: history as a random walk, forecast as a widening band
    x0, x1, ymid = 440, 792, 150
    rng = random.Random(4)
    hist, v = [], 0.0
    for _ in range(11):
        v += rng.uniform(-14, 14)
        hist.append(v)
    step = (x1 - x0) / 15
    pts = [(x0 + i * step, ymid + hv) for i, hv in enumerate(hist)]
    lx, ly = pts[-1]
    band_out, band_in = [], []
    for k in range(5):
        x = lx + k * step
        band_out.append((x, ly - 9 * math.sqrt(k) * 2.2, ly + 9 * math.sqrt(k) * 2.2))
        band_in.append((x, ly - 9 * math.sqrt(k) * 1.1, ly + 9 * math.sqrt(k) * 1.1))

    def band(b, op):
        top = " ".join(f"{x:.1f},{a:.1f}" for x, a, _ in b)
        bot = " ".join(f"{x:.1f},{c:.1f}" for x, _, c in reversed(b))
        return f'<polygon points="{top} {bot}" fill="{t["accent"]}" fill-opacity="{op}"/>'

    body += [
        f'<line x1="{x0}" x2="{x1}" y1="{ymid + 92}" y2="{ymid + 92}" stroke="{t["hair"]}"/>',
        f'<line x1="{lx:.1f}" x2="{lx:.1f}" y1="{ymid - 92}" y2="{ymid + 92}" stroke="{t["hair"]}" '
        f'stroke-dasharray="3 4"/>',
        band(band_out, 0.12 if theme == "light" else 0.18),
        band(band_in, 0.22 if theme == "light" else 0.30),
        f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" '
        f'stroke="{t["text"]}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>',
        f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{band_out[-1][0]:.1f}" y2="{ly:.1f}" '
        f'stroke="{t["accent"]}" stroke-width="2.2" stroke-dasharray="5 5" stroke-linecap="round"/>',
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="{t["accent"]}" stroke="{t["card"]}" stroke-width="2"/>',
        text(lx - 8, ymid + 112, "past cut-offs", 12, t["sub"], 500, "end"),
        text(lx + 8, ymid + 112, "forecast, 80% band", 12, t["accent"], 600),
    ]
    # stats
    body.append(f'<line x1="48" x2="{W - 48}" y1="292" y2="292" stroke="{t["hair"]}"/>')
    cols = [("67k", "cut-offs extracted, every one checked by two PDF engines"),
            ("0.105", "mean error (Z-score) on five held-out years"),
            ("60 → 59%", "predicted vs. actual admission rate: the odds are honest")]
    for i, (big, small) in enumerate(cols):
        body.append(stat(48 + i * 256, 344, big, small, t, 210,
                         color=t["accent"] if i == 2 else None))
    return svg(W, h, "\n".join(body),
               "Sarungal, live at sarungal.website. Forecasts Sri Lankan university admission cut-offs "
               "for every course and district with calibrated odds. 67 thousand cut-offs double-checked, "
               "0.105 Z mean error on held-out years, 60 percent predicted vs 59 percent actual.", gap=16)


def msi(t: dict, theme: str) -> str:
    h = 540
    body = [card(HALF, h, t),
            eyebrow(36, 56, "RESEARCH  ·  IN PROGRESS", t),
            text(36, 98, "Reading the slide", 30, t["text"], 700)]
    p, _ = para(36, 130, "Predicting a cancer immunotherapy marker straight from routine "
                "pathology slides, with attention that shows where the model looked.",
                15, t["sub"], HALF - 72)
    body.append(p)
    # attention over a grid of tissue patches
    cols, rows, cell, gap = 10, 6, 25, 6
    gx = (HALF - (cols * cell + (cols - 1) * gap)) / 2
    gy = 218
    hot = [(6.6, 2.2, 1.0), (2.4, 4.1, 0.65)]
    rng = random.Random(11)
    for r in range(rows):
        for c in range(cols):
            if rng.random() < 0.12:      # background, no tissue
                continue
            a = max(w * math.exp(-((c - hx) ** 2 + (r - hy) ** 2) / 3.2) for hx, hy, w in hot)
            x, y = gx + c * (cell + gap), gy + r * (cell + gap)
            if a > 0.12:
                body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="7" '
                            f'fill="{t["accent"]}" fill-opacity="{0.15 + 0.85 * a:.2f}"/>')
            else:
                body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="7" '
                            f'fill="{t["hair"]}" fill-opacity="{0.55 if theme == "light" else 0.7}"/>')
    body.append(stat(36, 438, "0.998 AUROC", "attention MIL on a synthetic benchmark, "
                     "vs. 0.64 for mean pooling", t, HALF - 72, big_size=28, color=t["accent"]))
    body.append(text(36, h - 22, "PyTorch  ·  foundation-model encoders  ·  TCGA", 12, t["sub"], 500))
    return svg(HALF, h, "\n".join(body),
               "Reading the slide: predicting microsatellite instability from H&E pathology slides with "
               "attention-based multiple-instance learning. 0.998 AUROC on a synthetic benchmark versus 0.64 "
               "for mean pooling; real-slide experiments in progress.", gap=16)


def tyode(t: dict, theme: str) -> str:
    h = 540
    body = [card(HALF, h, t),
            eyebrow(36, 56, "TEAM LEAD  ·  INDUSTRY PILOT", t),
            text(36, 98, "Tyode", 30, t["text"], 700)]
    p, _ = para(36, 130, "Every tire traced from builder to inspection, so a defect gets a "
                "cause, not a guess. Retrofit IoT and AI for tire plants.", 15, t["sub"], HALF - 72)
    body.append(p)
    # the trace: one tire, six linked records
    steps = ["Builder", "Machine", "Press", "Mold", "Cure", "Inspect"]
    y, x0, x1 = 330, 56, HALF - 56
    dx = (x1 - x0) / (len(steps) - 1)
    body.append(f'<line x1="{x0}" x2="{x1}" y1="{y}" y2="{y}" stroke="{t["accent"]}" stroke-width="2.5" '
                f'stroke-linecap="round" stroke-dasharray="1 0"/>')
    for i, s in enumerate(steps):
        x = x0 + i * dx
        last = i == len(steps) - 1
        body.append(f'<circle cx="{x:.1f}" cy="{y}" r="{11 if last else 8}" fill="{t["card"]}" '
                    f'stroke="{t["accent"]}" stroke-width="2.5"/>')
        if last:
            body.append(f'<circle cx="{x:.1f}" cy="{y}" r="5" fill="{t["accent"]}"/>')
        body.append(text(x, y + 34, s, 12, t["text"] if last else t["sub"], 600 if last else 500, "middle"))
    # a tire icon above the line
    tx, ty = x0, y - 64
    body += [f'<circle cx="{tx}" cy="{ty}" r="22" fill="none" stroke="{t["text"]}" stroke-width="7"/>',
             f'<circle cx="{tx}" cy="{ty}" r="9" fill="none" stroke="{t["sub"]}" stroke-width="2"/>',
             f'<path d="M{tx + 30} {ty} q 30 0 60 30" fill="none" stroke="{t["hair"]}" stroke-width="1.5" '
             f'stroke-dasharray="3 4"/>',
             text(tx + 36, ty - 8, "one label, survives the press", 12, t["sub"], 500)]
    body.append(stat(36, 438, "34 machines", "pilot line defined with a manufacturer, "
                     "after 17 client meetings", t, HALF - 72, big_size=28, color=t["accent"]))
    body.append(text(36, h - 22, "Next.js  ·  NestJS  ·  PostgreSQL  ·  MQTT  ·  ESP32", 12, t["sub"], 500))
    return svg(HALF, h, "\n".join(body),
               "Tyode: traceability and defect intelligence for tire manufacturers. Every tire linked to "
               "its builder, machine, press, mold, cure and inspection. 34-machine pilot line defined "
               "with a manufacturer.", gap=16)


def labforge(t: dict, theme: str) -> str:
    h = 220
    body = [card(W, h, t)]
    # benzene-style ring, floating in 3D-ish perspective
    cx, cy, R = 690, 110, 58
    atoms = [(cx + R * math.cos(math.radians(90 + 60 * k)),
              cy + R * 0.82 * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
    for k in range(6):
        (xa, ya), (xb, yb) = atoms[k], atoms[(k + 1) % 6]
        body.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" '
                    f'stroke="{t["sub"]}" stroke-width="3" stroke-linecap="round"/>')
    for k, (x, y) in enumerate(atoms):
        ox, oy = x + (x - cx) * 0.55, y + (y - cy) * 0.55
        body.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{ox:.1f}" y2="{oy:.1f}" '
                    f'stroke="{t["hair"]}" stroke-width="3" stroke-linecap="round"/>')
        body.append(f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="7" fill="{t["hair"]}"/>')
    for k, (x, y) in enumerate(atoms):
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{13 if k % 2 == 0 else 11}" '
                    f'fill="{t["accent"] if k % 2 == 0 else t["text"]}"/>')
    body += [eyebrow(48, 62, "VISIONOS  ·  BUILT IN 36 HOURS", t),
             text(48, 104, "LabForge", 34, t["text"], 700)]
    p, _ = para(48, 138, "Chemistry you can walk around. 3D molecules for Apple Vision Pro, "
                "2nd runner-up at the IX'25 National Designathon.", 15, t["sub"], 480)
    body.append(p)
    return svg(W, h, "\n".join(body),
               "LabForge: a visionOS app for 3D chemistry, built in 36 hours; 2nd runner-up at the "
               "IX'25 National Designathon.", gap=16)


STACK = [
    ("Languages", "Python  ·  TypeScript  ·  JavaScript  ·  Java  ·  SQL  ·  C++ (learning)"),
    ("Machine learning", "PyTorch  ·  scikit-learn  ·  NumPy  ·  pandas"),
    ("Methods", "Forecasting  ·  Calibration  ·  Multiple-instance learning  ·  Walk-forward validation"),
    ("Data extraction", "pdfplumber  ·  PyMuPDF"),
    ("Web and backend", "Next.js  ·  NestJS  ·  PostgreSQL  ·  Progressive web apps"),
    ("Hardware and cloud", "ESP32  ·  MQTT  ·  AWS  ·  visionOS  ·  Git"),
]


def stack(t: dict, theme: str) -> str:
    row = 56
    top = 118
    h = top + row * len(STACK) + 28
    body = [card(W, h, t),
            text(48, 70, "Tech specs", 34, t["text"], 700),
            text(48, 98, "What it's built with.", 15, t["sub"])]
    for i, (k, v) in enumerate(STACK):
        y = top + i * row
        body.append(f'<line x1="48" x2="{W - 48}" y1="{y}" y2="{y}" stroke="{t["hair"]}"/>')
        body.append(text(48, y + 34, k, 15, t["text"], 600))
        body.append(text(250, y + 34, v, 15, t["sub"], 400))
    return svg(W, h, "\n".join(body), "Tech specs. " + ". ".join(f"{k}: {v.replace('  ·  ', ', ')}"
                                                                  for k, v in STACK), gap=16)


def activity(t: dict, theme: str, weeks: list[tuple[dt.date, int]], total: int, today: dt.date) -> str:
    h = 300
    L, R, T, B = 48, 48, 130, 48
    pw, ph = W - L - R, h - T - B
    top = max(max(c for _, c in weeks), 1)
    slot = pw / len(weeks)
    bw = slot * 0.62
    body = [card(W, h, t),
            text(48, 70, "Shipping, weekly.", 34, t["text"], 700),
            text(48, 98, f"GitHub contributions, last {len(weeks)} weeks. Updated {today:%d %b %Y}.",
                 15, t["sub"]),
            text(W - 48, 70, f"{total:,}", 34, t["accent"], 700, "end"),
            text(W - 48, 98, "contributions this year", 15, t["sub"], 400, "end")]
    prev = None
    for i, (start, c) in enumerate(weeks):
        x = L + i * slot + (slot - bw) / 2
        bh = max(c / top * ph, 3)
        last = i == len(weeks) - 1
        fill, op = (t["accent"], 1) if last else (t["sub"], 0.35 if theme == "light" else 0.45)
        body.append(f'<rect x="{x:.1f}" y="{T + ph - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
                    f'rx="{min(bw / 2, 4):.1f}" fill="{fill}" fill-opacity="{op}">'
                    f"<title>Week of {start:%d %b}: {c}</title></rect>")
        if start.month != prev:
            body.append(text(x + bw / 2, h - 20, f"{start:%b}", 12, t["sub"], 500, "middle"))
            prev = start.month
    return svg(W, h, "\n".join(body), f"{total} GitHub contributions in the past year; "
               f"weekly bars for the last {len(weeks)} weeks.", gap=16)


def footer(t: dict, theme: str) -> str:
    h = 230
    body = [card(W, h, t),
            text(W / 2, 92, "Let's build something people use.", 36, t["text"], 700, "middle"),
            text(W / 2, 126, "Internships, research, or a hard problem: I'd love to hear about it.",
                 16, t["sub"], 400, "middle"),
            f'<rect x="{W / 2 - 80}" y="152" width="160" height="44" rx="22" fill="{t["accent"]}"/>',
            text(W / 2, 180, "Get in touch", 15, "#ffffff", 600, "middle")]
    return svg(W, h, "\n".join(body), "Let's build something people use. Get in touch by email.")


# --------------------------------------------------------------------------- data

QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch_calendar(token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme-builder"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if "errors" in payload:
        sys.exit(f"GraphQL error: {payload['errors']}")
    return payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def sample_calendar() -> dict:
    rng = random.Random(7)
    start = dt.date.today() - dt.timedelta(weeks=52)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    weeks = [{"contributionDays": [
        {"date": (start + dt.timedelta(days=7 * w + d)).isoformat(),
         "contributionCount": rng.choice([0, 0, 1, 2, 3, 5, 8])} for d in range(7)]} for w in range(53)]
    return {"totalContributions": sum(d["contributionCount"] for w in weeks for d in w["contributionDays"]),
            "weeks": weeks}


def weekly(cal: dict, n: int = 26) -> list[tuple[dt.date, int]]:
    return [(dt.date.fromisoformat(w["contributionDays"][0]["date"]),
             sum(d["contributionCount"] for d in w["contributionDays"])) for w in cal["weeks"][-n:]]


# --------------------------------------------------------------------------- main

def write(dir_: Path, name: str, theme: str, content: str) -> None:
    path = dir_ / f"{name}-{theme}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, metavar="DIR",
                    help="write an activity card from fake data into DIR (for local previews only)")
    args = ap.parse_args()

    for theme, t in THEMES.items():
        write(ASSETS, "hero", theme, hero(t, theme))
        write(ASSETS, "work", theme, section("Selected work.", "Built, shipped, and measured.", t))
        write(ASSETS, "projects/sarungal", theme, sarungal(t, theme))
        write(ASSETS, "projects/msi", theme, msi(t, theme))
        write(ASSETS, "projects/tyode", theme, tyode(t, theme))
        write(ASSETS, "projects/labforge", theme, labforge(t, theme))
        write(ASSETS, "stack", theme, stack(t, theme))
        write(ASSETS, "footer", theme, footer(t, theme))
        write(ASSETS, "buttons/email", theme, button("Email", t, primary=True, w=120))
        write(ASSETS, "buttons/linkedin", theme, button("LinkedIn", t, w=120))
        write(ASSETS, "buttons/sarungal", theme, button("Try Sarungal ↗", t, w=160))
    print(f"wrote static assets to {ASSETS}")

    token = os.environ.get("GITHUB_TOKEN")
    if token:
        cal, out = fetch_calendar(token), ASSETS
    elif args.sample:
        cal, out = sample_calendar(), args.sample
    else:
        print("GITHUB_TOKEN not set: activity card not rebuilt")
        return
    today = dt.date.today()
    for theme, t in THEMES.items():
        write(out, "activity", theme, activity(t, theme, weekly(cal), cal["totalContributions"], today))
    print(f"wrote activity card to {out}")


if __name__ == "__main__":
    main()
