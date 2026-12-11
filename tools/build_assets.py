#!/usr/bin/env python3
"""Render every image in the profile README.

Look: Apple "Pro". Black stages, titanium (silver) headlines with a slow sheen, one
electric-purple accent reserved for the number that matters, and motion that explains
the work: the forecast draws itself, the attention map breathes, a signal runs down
the tire trace. Cards are black in both GitHub themes (they are the artwork); the
section titles and buttons have light and dark versions, picked with <picture>.

    python tools/build_assets.py                 # static assets (+ activity if GITHUB_TOKEN is set)
    python tools/build_assets.py --sample DIR    # also write a fake activity card into DIR, for previews

Standard library only. .github/workflows/activity.yml reruns this with a token so the
activity card stays current; every other file comes out byte-identical.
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

# ---------------------------------------------------------------- tokens
STAGE = "#000000"        # card ground
TXT = "#f5f5f7"          # primary text on black
SUB = "#86868b"          # Apple secondary grey
DIM = "#48484a"          # quiet marks
ACC = "#bf5af2"          # the one accent (Apple purple)
ACC_HI = "#dcaaff"       # accent highlight, for glows
LIVE = "#30d158"

PAGE = {  # things that sit directly on GitHub's page, outside a card
    "light": dict(text="#1d1d1f", sub="#6e6e73", accent="#8944ab", primary="#8944ab"),
    "dark": dict(text="#f5f5f7", sub="#a1a1a6", accent="#c77dff", primary="#9d4edd"),
}

W, HALF = 840, 412
GAP = 16  # transparent space under each card so stacked images breathe


# ---------------------------------------------------------------- primitives

def svg(w, h, body, label, style="", defs="", gap=GAP) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h + gap}" width="{w}" height="{h + gap}" '
        f'role="img" aria-label="{escape(label)}" font-family="{escape(FONT)}">\n'
        f"<style>text{{font-kerning:normal}}{style}"
        f"@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}</style>\n"
        f"<defs>{defs}</defs>\n{body}\n</svg>\n")


def text(x, y, s, size, fill, weight=400, anchor="start", ls=None, extra="") -> str:
    ls = ls if ls is not None else (-0.025 * size if size >= 24 else -0.005 * size)
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}" letter-spacing="{ls:.2f}" {extra}>{escape(s)}</text>')


def measure(s: str, size: float) -> float:
    """Rough advance width for system sans: narrow, regular and wide glyph classes."""
    narrow, wide = set("iljtfr.,-'|!I ()"), set("mwMW@%")
    return size * sum(0.30 if c in narrow else 0.84 if c in wide else 0.66 if c.isupper() else 0.55 for c in s)


def wrap(s: str, size: float, width: float) -> list[str]:
    lines, cur = [], ""
    for word in s.split():
        nxt = f"{cur} {word}".strip()
        if cur and measure(nxt, size) > width:
            lines.append(cur)
            cur = word
        else:
            cur = nxt
    return lines + ([cur] if cur else [])


def para(x, y, s, size, fill, width, lh=1.4, weight=400) -> str:
    return "\n".join(text(x, y + i * size * lh, line, size, fill, weight)
                     for i, line in enumerate(wrap(s, size, width)))


def metal(x, y, s, size, weight=700, anchor="start", sheen=True) -> str:
    """Titanium headline: silver gradient, with a light sweep passing over it."""
    out = text(x, y, s, size, "url(#ti)", weight, anchor)
    if sheen:
        out += text(x, y, s, size, "url(#sh)", weight, anchor)
    return out


def stage(w, h, spot=(0.85, -0.1), r=28, sweep_to=None) -> tuple[str, str]:
    """Black card: purple spotlight, a fading dot grid, a light top edge. Returns (defs, body)."""
    sx, sy = spot
    sweep_to = sweep_to or w
    defs = (
        f'<clipPath id="clip"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>'
        f'<radialGradient id="spot" cx="{sx}" cy="{sy}" r="0.85">'
        f'<stop offset="0" stop-color="{ACC}" stop-opacity=".34"/>'
        f'<stop offset=".45" stop-color="{ACC}" stop-opacity=".07"/>'
        f'<stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="fade" cx="{sx}" cy="{max(sy, 0)}" r="0.9">'
        f'<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
        f'<mask id="fm"><rect width="{w}" height="{h}" fill="url(#fade)"/></mask>'
        f'<pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse">'
        f'<circle cx="1.5" cy="1.5" r="1" fill="#fff" fill-opacity=".09"/></pattern>'
        f'<linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        f'<stop offset=".6" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
        f'</linearGradient>'
        f'<linearGradient id="ti" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#ffffff"/><stop offset=".55" stop-color="#e3e3e8"/>'
        f'<stop offset="1" stop-color="#8e8e93"/></linearGradient>'
        f'<linearGradient id="sh" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="180" y2="0">'
        f'<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".9"/>'
        f'<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" values="-240 0;{sweep_to + 60} 0;{sweep_to + 60} 0" '
        f'keyTimes="0;.35;1" dur="7s" begin="1.2s" repeatCount="indefinite"/></linearGradient>'
    )
    body = (
        f'<g clip-path="url(#clip)"><rect width="{w}" height="{h}" fill="{STAGE}"/>'
        f'<rect width="{w}" height="{h}" fill="url(#dots)" mask="url(#fm)"/>'
        f'<rect class="breathe" width="{w}" height="{h}" fill="url(#spot)"/>'
        f'<rect x="{r}" y="0" width="{w - 2 * r}" height="1" fill="url(#edge)"/></g>'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="#fff" stroke-opacity=".1"/>'
    )
    return defs, body


# Resting state is the finished drawing; animations run *from* hidden, so reduced motion still shows everything.
BASE_CSS = (".breathe{animation:br 9s ease-in-out infinite}@keyframes br{50%{opacity:.55}}"
            ".draw{stroke-dasharray:1;animation:draw 1.8s .3s cubic-bezier(.65,0,.35,1) both}"
            "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
            ".late{animation:in .8s ease-out both}@keyframes in{from{opacity:0}}")


def label(x, y, s, size=13, fill=SUB, anchor="start") -> str:
    return text(x, y, s, size, fill, 600, anchor, ls=0)


def chips(x, y, items, size=12.5) -> str:
    out = []
    for it in items:
        w = measure(it, size) + 24
        out.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="26" rx="13" fill="#fff" fill-opacity=".07" '
                   f'stroke="#fff" stroke-opacity=".1"/>')
        out.append(text(x + 12, y + 17.5, it, size, "#d1d1d6", 500, ls=0))
        x += w + 6
    return "".join(out)


def stat(x, y, big, small, width, accent=False, size=38) -> str:
    big_svg = (text(x, y, big, size, ACC, 700) if accent else metal(x, y, big, size, sheen=False))
    return big_svg + para(x, y + 24, small, 13, SUB, width, lh=1.35)


# ---------------------------------------------------------------- hero

def hero() -> str:
    h = 440
    defs, bg = stage(W, h, spot=(0.82, 0.05), sweep_to=560)
    gx, gy, gw, gh = 556, 44, 244, 352          # "Right now" widget, on glass
    defs += (f'<linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".09"/>'
             f'<stop offset="1" stop-color="#fff" stop-opacity=".03"/></linearGradient>')
    about = [  # (label, value, colour): what's on the bench right now, one iMac colour per row
        ("BUILDING", "Sarungal: university cut-off forecasts", "#c77dff"),
        ("RESEARCHING", "Cancer biomarkers from pathology slides", "#ff4f79"),
        ("LEADING", "Tyode: traceability for tire plants", "#ff9f0a"),
    ]
    rx, y = gx + 24, gy + 92
    rows = []
    for i, (lbl, value, col) in enumerate(about):
        lines = wrap(value, 14.5, gw - 48)
        if i:
            rows.append(f'<line x1="{rx}" x2="{gx + gw - 24}" y1="{y - 24}" y2="{y - 24}" stroke="#fff" stroke-opacity=".08"/>')
        g = [f'<circle cx="{rx + 3.5}" cy="{y - 4}" r="3.5" fill="{col}"/>',
             text(rx + 14, y, lbl, 10.5, col, 700, ls=0.9)]
        for j, line in enumerate(lines):
            g.append(text(rx, y + 21 + j * 19, line, 14.5, TXT, 600, ls=-0.1))
        rows.append(f'<g class="late" style="animation-delay:{0.5 + i * 0.18:.2f}s">{"".join(g)}</g>')
        y += 21 + (len(lines) - 1) * 19 + 46
    body = [
        bg,
        text(56, 72, "HEY, I’M", 13, SUB, 700, ls=1.6),
        metal(56, 128, "Dananji Sendanayake.", 44),
        text(56, 186, "I ask computers", 34, "#6e6e73", 700),
        text(56, 228, "difficult questions.", 34, TXT, 700),
        para(56, 270, "I’m exploring how machines learn to answer them.", 17, "#c7c7cc", 450),
        para(56, 314, "Computer Science undergraduate focused on machine learning, intelligent systems "
             "and applied AI research.", 14, SUB, 440),
        text(56, 374, "MACHINE LEARNING  ·  INTELLIGENT SYSTEMS  ·  AI RESEARCH", 11.5, ACC, 700, ls=1.2),
        f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="22" fill="url(#glass)" stroke="#fff" stroke-opacity=".14"/>',
        text(gx + 24, gy + 42, "Right now", 20, TXT, 700),
        f'<circle cx="{gx + gw - 30}" cy="{gy + 36}" r="4.5" fill="{LIVE}"><animate attributeName="opacity" '
        f'values="1;.25;1" dur="2.6s" repeatCount="indefinite"/></circle>',
    ] + rows
    return svg(W, h, "\n".join(body),
               "Hey, I'm Dananji Sendanayake. I ask computers difficult questions. I'm exploring how machines "
               "learn to answer them. Computer Science undergraduate focused on machine learning, intelligent "
               "systems and applied AI research. Right now: building Sarungal, university cut-off forecasts; "
               "researching cancer biomarkers from pathology slides; leading Tyode, traceability for tire plants.",
               BASE_CSS, defs)


# ---------------------------------------------------------------- page-level pieces (light + dark)

def button(lbl: str, theme: str, primary=False, w=130) -> str:
    p, h = PAGE[theme], 44
    if primary:
        body = (f'<rect width="{w}" height="{h}" rx="22" fill="{p["primary"]}"/>'
                + text(w / 2, 28, lbl, 15, "#ffffff", 600, "middle", ls=0))
    else:
        tw = measure(lbl, 15)
        x = (w - tw - 12) / 2
        body = (text(x, 28, lbl, 15, p["accent"], 500, ls=0)
                + f'<path d="M{x + tw + 6:.1f} 18.5l4.5 4.5-4.5 4.5" fill="none" stroke="{p["accent"]}" '
                  f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')
    return svg(w, h, body, lbl, gap=0)


def section(title: str, subtitle: str, theme: str) -> str:
    p, h = PAGE[theme], 92
    return svg(W, h, text(6, 50, title, 36, p["text"], 700) + text(6, 80, subtitle, 17, p["sub"]),
               f"{title} {subtitle}", gap=0)


# ---------------------------------------------------------------- projects

def sarungal() -> str:
    h = 450
    defs, bg = stage(W, h, spot=(0.9, 0.0), sweep_to=300)
    x0, x1, ymid = 452, 796, 158
    rng = random.Random(4)
    hist, v = [], 0.0
    for _ in range(11):
        v += rng.uniform(-15, 15)
        hist.append(v)
    step = (x1 - x0) / 15
    pts = [(x0 + i * step, ymid + hv) for i, hv in enumerate(hist)]
    lx, ly = pts[-1]

    def band(k_scale):
        top = [(lx + k * step, ly - 20 * math.sqrt(k) * k_scale) for k in range(5)]
        bot = [(lx + k * step, ly + 20 * math.sqrt(k) * k_scale) for k in range(5)]
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in top + bot[::-1])

    defs += (f'<linearGradient id="bandg" x1="0" x2="1"><stop offset="0" stop-color="{ACC}" stop-opacity=".55"/>'
             f'<stop offset="1" stop-color="{ACC}" stop-opacity=".12"/></linearGradient>'
             f'<radialGradient id="glow"><stop offset="0" stop-color="{ACC_HI}" stop-opacity=".9"/>'
             f'<stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>')
    body = [
        bg,
        label(48, 66, "Live  ·  sarungal.website", 13, ACC),
        metal(48, 116, "Sarungal", 48),
        para(48, 154, "Which university course can I actually get into? Forecasts for every course and "
             "district in Sri Lanka, with honest odds.", 16.5, SUB, 360),
        chips(48, 222, ["Python", "PyMuPDF", "Offline PWA", "English / සිංහල"]),
        # chart
        f'<line x1="{x0}" x2="{x1}" y1="{ymid + 96}" y2="{ymid + 96}" stroke="#fff" stroke-opacity=".12"/>',
        f'<line x1="{lx:.1f}" x2="{lx:.1f}" y1="{ymid - 96}" y2="{ymid + 96}" stroke="#fff" stroke-opacity=".18" stroke-dasharray="2 5"/>',
        f'<polygon class="late" style="animation-delay:1.9s" points="{band(1.0)}" fill="url(#bandg)" fill-opacity=".45"/>',
        f'<polygon class="late" style="animation-delay:1.9s" points="{band(0.5)}" fill="url(#bandg)"/>',
        f'<polyline class="draw" pathLength="1" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" '
        f'stroke="{TXT}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>',
        f'<g class="late" style="animation-delay:1.9s"><circle cx="{lx:.1f}" cy="{ly:.1f}" r="20" fill="url(#glow)">'
        f'<animate attributeName="r" values="12;24;12" dur="3s" repeatCount="indefinite"/></circle>'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5.5" fill="{ACC}" stroke="#fff" stroke-width="2"/></g>',
        text(lx - 10, ymid + 118, "8 years of cut-offs", 12, SUB, 500, "end", ls=0),
        text(lx + 10, ymid + 118, "next year, 80% band", 12, ACC, 600, ls=0),
        # stats
        f'<line x1="48" x2="{W - 48}" y1="310" y2="310" stroke="#fff" stroke-opacity=".1"/>',
        stat(48, 366, "67k", "cut-offs extracted, every one checked by two PDF engines", 210),
        stat(304, 366, "0.105", "mean error (Z-score) on five held-out years", 210),
        stat(560, 366, "60 → 59%", "predicted vs. actual admission rate: the odds are honest", 230, accent=True),
    ]
    return svg(W, h, "\n".join(body),
               "Sarungal, live at sarungal.website. Forecasts Sri Lankan university admission cut-offs for every "
               "course and district with honest odds. 67 thousand cut-offs double-checked, 0.105 Z mean error on "
               "held-out years, 60 percent predicted vs 59 percent actual.", BASE_CSS, defs)


def msi() -> str:
    h = 560
    defs, bg = stage(HALF, h, spot=(0.8, 0.45), r=28, sweep_to=300)
    body = [bg,
            label(34, 60, "Research  ·  in progress", 13, ACC),
            metal(34, 104, "Reading the slide", 32),
            para(34, 138, "Predicting a cancer immunotherapy marker straight from routine pathology slides, "
                 "with attention that shows where the model looked.", 15, SUB, HALF - 68)]
    cols, rows, cell, gap = 9, 6, 30, 6
    gx = (HALF - (cols * cell + (cols - 1) * gap)) / 2
    gy = 222
    hot = [(5.8, 2.0, 1.0), (1.8, 4.0, 0.7)]
    rng = random.Random(11)
    for r in range(rows):
        for c in range(cols):
            if rng.random() < 0.13:
                continue
            a = max(wt * math.exp(-((c - hx) ** 2 + (r - hy) ** 2) / 3.0) for hx, hy, wt in hot)
            x, y = gx + c * (cell + gap), gy + r * (cell + gap)
            if a > 0.14:
                lo, hi = 0.12 + 0.35 * a, 0.2 + 0.8 * a
                delay = (1 - a) * 1.6 + (c + r) * 0.04
                body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="8" fill="{ACC}" fill-opacity="{lo:.2f}">'
                            f'<animate attributeName="fill-opacity" values="{lo:.2f};{hi:.2f};{lo:.2f}" dur="4.2s" '
                            f'begin="{delay:.2f}s" repeatCount="indefinite"/></rect>')
            else:
                body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="8" fill="#fff" fill-opacity=".07"/>')
    body.append(stat(34, 466, "0.998", "AUROC with attention MIL on a synthetic benchmark, vs. 0.64 for mean pooling",
                     HALF - 68, accent=True, size=34))
    body.append(text(34, h - 24, "PyTorch  ·  Foundation-model encoders  ·  TCGA", 12, SUB, 500, ls=0))
    return svg(HALF, h, "\n".join(body),
               "Reading the slide: predicting microsatellite instability from pathology slides with attention-based "
               "multiple-instance learning. 0.998 AUROC on a synthetic benchmark versus 0.64 for mean pooling; "
               "real-slide experiments in progress.", BASE_CSS, defs)


def tyode() -> str:
    h = 560
    defs, bg = stage(HALF, h, spot=(0.2, 0.5), r=28, sweep_to=200)
    body = [bg,
            label(34, 60, "Team lead  ·  industry pilot", 13, ACC),
            metal(34, 104, "Tyode", 32),
            para(34, 138, "Every tire traced from builder to inspection, so a defect gets a cause, not a guess. "
                 "Retrofit IoT and AI for tire plants.", 15, SUB, HALF - 68)]
    steps = ["Builder", "Machine", "Press", "Mold", "Cure", "Inspect"]
    y, x0, x1 = 362, 52, HALF - 52
    dx = (x1 - x0) / (len(steps) - 1)
    dur = 4.0
    # tire, drawn as a ring with tread ticks, slowly turning
    tx, ty = HALF / 2, 268
    ticks = "".join(f'<line x1="{tx + 44 * math.cos(math.radians(a)):.1f}" y1="{ty + 44 * math.sin(math.radians(a)):.1f}" '
                    f'x2="{tx + 52 * math.cos(math.radians(a)):.1f}" y2="{ty + 52 * math.sin(math.radians(a)):.1f}"/>'
                    for a in range(0, 360, 15))
    body += [
        f'<g><animateTransform attributeName="transform" type="rotate" from="0 {tx} {ty}" to="360 {tx} {ty}" dur="24s" repeatCount="indefinite"/>'
        f'<circle cx="{tx}" cy="{ty}" r="40" fill="none" stroke="url(#ti)" stroke-width="16"/>'
        f'<g stroke="#000" stroke-width="2.5">{ticks}</g>'
        f'<circle cx="{tx}" cy="{ty}" r="22" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/>'
        f'<rect x="{tx - 9}" y="{ty - 48}" width="18" height="8" rx="2" fill="{ACC}"/></g>',
        text(tx + 64, ty + 4, "one label,", 12, SUB, 500, ls=0),
        text(tx + 64, ty + 20, "survives the press", 12, SUB, 500, ls=0),
        f'<line x1="{x0}" x2="{x1}" y1="{y}" y2="{y}" stroke="#fff" stroke-opacity=".18" stroke-width="2"/>',
    ]
    for i, s in enumerate(steps):
        x = x0 + i * dx
        f = i / (len(steps) - 1) * 0.8
        kt = f"0;{max(f - 0.001, 0):.3f};{f:.3f};{min(f + 0.15, 0.999):.3f};1" if f > 0 else "0;0.15;0.3;0.5;1"
        vals = f"#000;#000;{ACC};#000;#000" if f > 0 else f"{ACC};#000;#000;#000;{ACC}"
        body.append(f'<circle cx="{x:.1f}" cy="{y}" r="8" fill="#000" stroke="{ACC}" stroke-width="2.4">'
                    f'<animate attributeName="fill" values="{vals}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/></circle>')
        body.append(text(x, y + 32, s, 11.5, TXT if i == len(steps) - 1 else SUB, 600 if i == len(steps) - 1 else 500,
                         "middle", ls=0))
    body.append(f'<circle cy="{y}" r="4" fill="#fff"><animate attributeName="cx" values="{x0};{x1};{x1}" '
                f'keyTimes="0;.8;1" dur="{dur}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;.8;1" dur="{dur}s" repeatCount="indefinite"/></circle>')
    body.append(stat(34, 466, "34 machines", "pilot line defined with a manufacturer, after 17 client meetings",
                     HALF - 68, accent=True, size=34))
    body.append(text(34, h - 24, "Next.js  ·  NestJS  ·  PostgreSQL  ·  MQTT  ·  ESP32", 12, SUB, 500, ls=0))
    return svg(HALF, h, "\n".join(body),
               "Tyode: traceability and defect intelligence for tire manufacturers. Every tire linked to its builder, "
               "machine, press, mold, cure and inspection. 34-machine pilot line defined with a manufacturer.",
               BASE_CSS, defs)


def labforge() -> str:
    h = 250
    defs, bg = stage(W, h, spot=(0.82, 0.5), sweep_to=300)
    cx, cy, R = 668, 125, 56
    defs += (f'<radialGradient id="atomA" cx=".35" cy=".3"><stop offset="0" stop-color="{ACC_HI}"/>'
             f'<stop offset="1" stop-color="#0a4fa8"/></radialGradient>'
             f'<radialGradient id="atomB" cx=".35" cy=".3"><stop offset="0" stop-color="#ffffff"/>'
             f'<stop offset="1" stop-color="#6e6e73"/></radialGradient>'
             f'<radialGradient id="atomH" cx=".35" cy=".3"><stop offset="0" stop-color="#8e8e93"/>'
             f'<stop offset="1" stop-color="#2c2c2e"/></radialGradient>')
    atoms = [(cx + R * math.cos(math.radians(90 + 60 * k)), cy + R * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
    mol = []
    for k in range(6):
        (xa, ya), (xb, yb) = atoms[k], atoms[(k + 1) % 6]
        mol.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="#fff" stroke-opacity=".5" stroke-width="3"/>')
    for x, y in atoms:
        ox, oy = cx + (x - cx) * 1.6, cy + (y - cy) * 1.6
        mol.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{ox:.1f}" y2="{oy:.1f}" stroke="#fff" stroke-opacity=".25" stroke-width="3"/>'
                   f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="7" fill="url(#atomH)"/>')
    for k, (x, y) in enumerate(atoms):
        mol.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{14 if k % 2 == 0 else 12}" fill="url(#atom{"A" if k % 2 == 0 else "B"})"/>')
    body = [bg,
            f'<g><animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
            f'dur="40s" repeatCount="indefinite"/>{"".join(mol)}</g>',
            label(48, 70, "visionOS  ·  built in 36 hours", 13, ACC),
            metal(48, 120, "LabForge", 40),
            para(48, 158, "Chemistry you can walk around. 3D molecules for Apple Vision Pro, 2nd runner-up "
                 "at the IX'25 National Designathon.", 16, SUB, 440)]
    return svg(W, h, "\n".join(body),
               "LabForge: a visionOS app for 3D chemistry, built in 36 hours; 2nd runner-up at the IX'25 National "
               "Designathon.", BASE_CSS, defs)


# ---------------------------------------------------------------- tech, activity, footer

TECH = [
    ("Languages", ["Python", "TypeScript", "JavaScript", "Java", "SQL"]),
    ("Machine learning", ["PyTorch", "scikit-learn", "NumPy", "pandas"]),
    ("Methods", ["Forecasting", "Calibration", "Multiple-instance learning", "Walk-forward validation"]),
    ("Data", ["pdfplumber", "PyMuPDF"]),
    ("Web & backend", ["Next.js", "NestJS", "PostgreSQL", "PWAs"]),
    ("Hardware & cloud", ["ESP32", "MQTT", "AWS", "visionOS", "Git"]),
]
CORE: set[str] = set()   # chips lit in the accent; none for now


def technologies() -> str:
    x0, x1, ch, gap = 236, W - 48, 34, 8
    y = 150
    rows = []
    for gi, (group, items) in enumerate(TECH):
        if gi:
            rows.append(f'<line x1="48" x2="{W - 48}" y1="{y - 15}" y2="{y - 15}" stroke="#fff" stroke-opacity=".08"/>')
        rows.append(text(48, y + 22, group, 15, TXT, 600, ls=0))
        x = x0
        for it in items:
            w = measure(it, 14) + 32
            if x + w > x1:
                x, y = x0, y + ch + 10
            core = it in CORE
            rows.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{ch}" rx="{ch / 2}" '
                        + (f'fill="{ACC}" fill-opacity=".16" stroke="{ACC}" stroke-opacity=".6"/>' if core else
                           'fill="#fff" fill-opacity=".06" stroke="#fff" stroke-opacity=".1"/>'))
            rows.append(text(x + 16, y + 22, it, 14, ACC_HI if core else "#d1d1d6", 600 if core else 500, ls=0))
            x += w + gap
        y += ch + 30
    h = y + 12
    defs, bg = stage(W, h, spot=(0.95, 0.0), sweep_to=420)
    body = [bg, metal(48, 78, "Core technologies.", 36),
            text(48, 108, "The tools behind the work.", 16, SUB)] + rows
    lbl = "Core technologies. " + ". ".join(f"{g}: {', '.join(i)}" for g, i in TECH)
    return svg(W, h, "\n".join(body), lbl, BASE_CSS, defs)


def activity(weeks: list[tuple[dt.date, int]], total: int, today: dt.date) -> str:
    h = 320
    defs, bg = stage(W, h, spot=(0.95, 0.9), sweep_to=380)
    L, R, T, B = 48, 48, 140, 46
    pw, ph = W - L - R, h - T - B
    top = max(max(c for _, c in weeks), 1)
    slot = pw / len(weeks)
    bw = slot * 0.6
    defs += (f'<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/>'
             f'<stop offset="1" stop-color="#fff" stop-opacity=".12"/></linearGradient>'
             f'<linearGradient id="barA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACC_HI}"/>'
             f'<stop offset="1" stop-color="{ACC}"/></linearGradient>')
    body = [bg, metal(48, 78, "Shipping, weekly.", 36),
            text(48, 108, f"GitHub contributions, last {len(weeks)} weeks. Updated {today:%d %b %Y}.", 15, SUB),
            text(W - 48, 80, f"{total:,}", 40, ACC, 700, "end"),
            text(W - 48, 108, "contributions this year", 15, SUB, 400, "end")]
    prev = None
    for i, (start, c) in enumerate(weeks):
        x = L + i * slot + (slot - bw) / 2
        bh = max(c / top * ph, 3)
        last = i == len(weeks) - 1
        body.append(f'<rect class="grow" style="animation-delay:{i * 0.035:.2f}s" x="{x:.1f}" y="{T + ph - bh:.1f}" '
                    f'width="{bw:.1f}" height="{bh:.1f}" rx="{min(bw / 2, 4):.1f}" fill="url(#{"barA" if last else "bar"})">'
                    f"<title>Week of {start:%d %b}: {c}</title></rect>")
        if start.month != prev:
            body.append(text(x + bw / 2, h - 18, f"{start:%b}", 12, SUB, 500, "middle", ls=0))
            prev = start.month
    css = BASE_CSS + (".grow{transform-box:fill-box;transform-origin:bottom;"
                      "animation:grow .9s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleY(0)}}")
    return svg(W, h, "\n".join(body), f"{total} GitHub contributions in the past year; weekly bars for the last "
               f"{len(weeks)} weeks.", css, defs)


def footer() -> str:
    h = 360
    defs, bg = stage(W, h, spot=(0.5, 1.05), sweep_to=W)
    bw = 200
    body = [bg,
            text(W / 2, 92, "Got something worth building?", 17, SUB, 600, "middle", ls=0),
            metal(W / 2, 160, "Let's build something", 56, anchor="middle"),
            metal(W / 2, 222, "people use.", 56, anchor="middle"),
            text(W / 2, 262, "A product, a research idea, or a problem worth losing sleep over.", 17, SUB, 400, "middle", ls=0),
            f'<rect x="{W / 2 - bw / 2}" y="286" width="{bw}" height="50" rx="25" fill="#fff"/>',
            text(W / 2 - 8, 317, "Get in touch", 16, "#1d1d1f", 600, "middle", ls=0),
            f'<path d="M{W / 2 + 52} 306l5 5-5 5" fill="none" stroke="#1d1d1f" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round"/>']
    return svg(W, h, "\n".join(body), "Got something worth building? Let's build something people use. A product, "
               "a research idea, or a problem worth losing sleep over. Get in touch by email.", BASE_CSS, defs, gap=0)


# ---------------------------------------------------------------- data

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


# ---------------------------------------------------------------- main

def write(dir_: Path, name: str, content: str, themes=("light", "dark")) -> None:
    """Cards are identical in both themes; still written as a pair so README markup stays uniform."""
    for theme in themes:
        path = dir_ / f"{name}-{theme}.svg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else content(theme), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, metavar="DIR",
                    help="write an activity card from fake data into DIR (for local previews only)")
    args = ap.parse_args()

    write(ASSETS, "hero", hero())
    write(ASSETS, "work", lambda th: section("Selected work.", "Built, shipped, and measured.", th))
    write(ASSETS, "projects/sarungal", sarungal())
    write(ASSETS, "projects/msi", msi())
    write(ASSETS, "projects/tyode", tyode())
    write(ASSETS, "projects/labforge", labforge())
    write(ASSETS, "tech", technologies())
    write(ASSETS, "footer", footer())
    write(ASSETS, "buttons/email", lambda th: button("Email", th, primary=True, w=112))
    write(ASSETS, "buttons/linkedin", lambda th: button("LinkedIn", th, w=112))
    write(ASSETS, "buttons/sarungal", lambda th: button("Try Sarungal", th, w=140))
    print(f"wrote static assets to {ASSETS}")

    token = os.environ.get("GITHUB_TOKEN")
    if token:
        cal, out = fetch_calendar(token), ASSETS
    elif args.sample:
        cal, out = sample_calendar(), args.sample
    else:
        print("GITHUB_TOKEN not set: activity card not rebuilt")
        return
    write(out, "activity", activity(weekly(cal), cal["totalContributions"], dt.date.today()))
    print(f"wrote activity card to {out}")


if __name__ == "__main__":
    main()
