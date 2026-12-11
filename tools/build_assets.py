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
import base64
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
# Every card is drawn twice: once for GitHub's light theme, once for dark. use(theme) swaps these.
THEME = {
    "light": dict(  # white card, ink type, one lavender-purple accent
        STAGE='#ffffff',
        ground=('#ffffff', '#ffffff'),
        line=('#000', 0.08),
        panel=('#fff', 0.95, 0.85),
        chip=('#f4f1fb', 1),
        tile=('#fff', 1, 0.95),
        bubble='#f7f5fc',
        bold=False,
        TXT='#1d1d1f',
        SUB='#6e6e73',
        ACC='#6e4bd8',
        ACC_HI='#e9e2fd',
        LIVE='#28a745',
        dot=('#1d1d1f', 0),
        ti=('#1d1d1f', '#1d1d1f'),
        pg=('#6e4bd8', '#6e4bd8', '#6e4bd8'),
        sheen=('#ffffff', 0),
        ink2='#424245',
        muted='#8a8496',
        btn='#1d1d1f',
        btn_text='#ffffff',
        rows=('#6e4bd8', '#8a63f0', '#5a3cc0'),
        ring=('#6e4bd8', '#6e4bd8', '#6e4bd8'),
    ),
    "dark": dict(  # graphite card, white type, soft lavender accent
        STAGE='#161618',
        ground=('#1a1a1d', '#1a1a1d'),
        line=('#fff', 0.09),
        panel=('#fff', 0.06, 0.03),
        chip=('#fff', 0.07),
        tile=('#fff', 0.06, 0.03),
        bubble='#232027',
        bold=False,
        TXT='#f5f5f7',
        SUB='#b4aec4',
        ACC='#b9a3ff',
        ACC_HI='#e9e2fd',
        LIVE='#30d158',
        dot=('#ffffff', 0),
        ti=('#ffffff', '#ffffff'),
        pg=('#b9a3ff', '#b9a3ff', '#b9a3ff'),
        sheen=('#ffffff', 0),
        ink2='#d6d1e3',
        muted='#8f899e',
        btn='#f5f5f7',
        btn_text='#1d1d1f',
        rows=('#b9a3ff', '#d2c4ff', '#9f86ff'),
        ring=('#b9a3ff', '#b9a3ff', '#b9a3ff'),
    ),
    "bold_light": dict(  # every card in GitHub's light theme: white, a lavender gradient glow, frosted glass
        STAGE="#fbfaff", TXT="#1d1d1f", SUB="#6e6e73", ACC="#7c3aed", ACC_HI="#ede9fe", LIVE="#28a745",
        ground=("#ffffff", "#f8f5ff", "#efe9ff"), dot=("#000000", 0), ti=("#1d1d1f", "#3a3a3c"),
        pg=("#1d1d1f", "#7c3aed", "#a78bfa"), sheen=("#ffffff", 0), line=("#7c3aed", .14),
        panel=("#fff", .72, .5), chip=("#fff", .7), tile=("#fff", .75, .55), ink2="#424245",
        muted="#86868b", btn="#7c3aed", btn_text="#ffffff", bubble="rgba(255,255,255,0.6)",
        rows=("#7c3aed", "#6d28d9", "#8b5cf6"), ring=("#7c3aed", "#c4b5fd", "#4f46e5"),
        blobs=(("#a78bfa", .55), ("#ddd6fe", .8), ("#818cf8", .3)), bold=True,
    ),
    "bold": dict(  # every card in GitHub's dark theme: black, a lavender gradient glow, frosted glass
        STAGE="#0a0a0c", TXT="#ffffff", SUB="#a9a6b4", ACC="#c4b5fd", ACC_HI="#ede9fe", LIVE="#30d158",
        ground=("#09090b", "#100d16", "#1a1328"), dot=("#ffffff", 0), ti=("#ffffff", "#e4e0ee"),
        pg=("#ffffff", "#ddd2ff", "#a78bfa"), sheen=("#ffffff", .3), line=("#fff", .12),
        panel=("#fff", .11, .04), chip=("#fff", .08), tile=("#fff", .08, .04), ink2="#e4e0ee",
        muted="#7d7a88", btn="#c4b5fd", btn_text="#140d24", bubble="rgba(255,255,255,0.06)",
        rows=("#c4b5fd", "#ddd2ff", "#a78bfa"), ring=("#c4b5fd", "#ffffff", "#8b5cf6"),
        blobs=(("#7c3aed", .55), ("#c4b5fd", .3), ("#4f46e5", .35)), bold=True,
    ),
}
T: dict = {}


def use(theme: str) -> None:
    """Point the module-level colour names at one theme before drawing."""
    T.clear()
    T.update(THEME[theme])
    globals().update({k: T[k] for k in ("STAGE", "TXT", "SUB", "ACC", "ACC_HI", "LIVE")})


use("light")

PAGE = {  # things that sit directly on GitHub's page, outside a card
    "light": dict(text="#1d1d1f", sub="#6e6e73", accent="#6d28d9", primary="#c4b5fd", primary_text="#140d24"),
    "dark": dict(text="#f5f5f7", sub="#a1a1a6", accent="#c4b5fd", primary="#c4b5fd", primary_text="#140d24"),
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
    """Card ground. Plain: clean surface, faint dot grid, hairline edge. Bold: midnight-to-electric
    gradient with a blueprint grid and one crisp light streak. Returns (defs, body)."""
    sx, sy = spot
    sweep_to = sweep_to or w
    g = T["ground"]
    if T["bold"]:
        ground = (f'<linearGradient id="ground" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{g[0]}"/>'
                  f'<stop offset=".55" stop-color="{g[1]}"/><stop offset="1" stop-color="{g[2]}"/></linearGradient>')
    else:
        ground = (f'<linearGradient id="ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{g[0]}"/>'
                  f'<stop offset="1" stop-color="{g[1]}"/></linearGradient>')
    defs = (
        f'<clipPath id="clip"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>' + ground +
        f'<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="60"/></filter>' +
        f'<radialGradient id="fade" cx="{sx}" cy="{max(sy, 0)}" r="0.95">'
        f'<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
        f'<mask id="fm"><rect width="{w}" height="{h}" fill="url(#fade)"/></mask>'
        f'<pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse">'
        f'<circle cx="1.5" cy="1.5" r="1" fill="{T["dot"][0]}" fill-opacity="{T["dot"][1]}"/></pattern>'
        f'<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
        f'<path d="M32 0H0V32" fill="none" stroke="#fff" stroke-opacity=".07" stroke-width="1"/></pattern>'
        f'<radialGradient id="hot" cx="{sx}" cy="{max(sy, 0)}" r=".6"><stop offset="0" stop-color="{T["ACC"]}" stop-opacity=".35"/>'
        f'<stop offset="1" stop-color="{T["ACC"]}" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="streak" x1="0" x2="1"><stop offset="0" stop-color="{T["ACC"]}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{T["ACC"]}" stop-opacity=".9"/><stop offset="1" stop-color="{T["ACC"]}" stop-opacity="0"/></linearGradient>'
        f'<linearGradient id="ti" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{T["ti"][0]}"/><stop offset="1" stop-color="{T["ti"][1]}"/></linearGradient>'
        f'<linearGradient id="pg" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{T["pg"][0]}"/><stop offset=".55" stop-color="{T["pg"][1]}"/>'
        f'<stop offset="1" stop-color="{T["pg"][2]}"/></linearGradient>'
        f'<linearGradient id="sh" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="180" y2="0">'
        f'<stop offset="0" stop-color="{T["sheen"][0]}" stop-opacity="0"/><stop offset=".5" stop-color="{T["sheen"][0]}" stop-opacity="{T["sheen"][1]}"/>'
        f'<stop offset="1" stop-color="{T["sheen"][0]}" stop-opacity="0"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" values="-240 0;{sweep_to + 60} 0;{sweep_to + 60} 0" '
        f'keyTimes="0;.35;1" dur="7s" begin="1.2s" repeatCount="indefinite"/></linearGradient>'
    )
    if T["bold"]:
        (c1, o1), (c2, o2), (c3, o3) = T["blobs"]
        cx, cy = sx * w, max(sy, 0) * h
        texture = (f'<g class="breathe" filter="url(#soft)">'
                   f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{w * .3:.0f}" ry="{h * .5:.0f}" fill="{c1}" opacity="{o1}"/>'
                   f'<ellipse cx="{cx - w * .2:.0f}" cy="{cy + h * .45:.0f}" rx="{w * .2:.0f}" ry="{h * .3:.0f}" fill="{c3}" opacity="{o3}"/>'
                   f'<ellipse cx="{cx + w * .04:.0f}" cy="{cy + h * .25:.0f}" rx="{w * .12:.0f}" ry="{h * .22:.0f}" fill="{c2}" opacity="{o2}"/></g>')
    else:
        texture = ""
    body = (
        f'<g clip-path="url(#clip)"><rect width="{w}" height="{h}" fill="url(#ground)"/>{texture}</g>'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="{T["line"][0]}" stroke-opacity="{T["line"][1]}"/>'
    )
    return defs, body


# Resting state is the finished drawing; animations run *from* hidden, so reduced motion still shows everything.
BASE_CSS = (".breathe{animation:br 9s ease-in-out infinite}@keyframes br{50%{opacity:.7}}"
            ".draw{stroke-dasharray:1;animation:draw 1.8s .3s cubic-bezier(.65,0,.35,1) both}"
            "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
            ".late{animation:in .8s ease-out both}@keyframes in{from{opacity:0}}")


def label(x, y, s, size=13, fill=SUB, anchor="start") -> str:
    return text(x, y, s, size, fill, 600, anchor, ls=0)


def chips(x, y, items, size=12.5) -> str:
    out = []
    for it in items:
        w = measure(it, size) + 24
        out.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="26" rx="13" fill="{T["chip"][0]}" fill-opacity="{T["chip"][1]}" '
                   f'stroke="{T["line"][0]}" stroke-opacity="{T["line"][1]}"/>')
        out.append(text(x + 12, y + 17.5, it, size, TXT, 500, ls=0))
        x += w + 6
    return "".join(out)


def stat(x, y, big, small, width, accent=False, size=38) -> str:
    big_svg = (text(x, y, big, size, ACC, 700) if accent else metal(x, y, big, size, sheen=False))
    return big_svg + para(x, y + 24, small, 13, SUB, width, lh=1.35)


# ---------------------------------------------------------------- hero

# The tagline is "I ask computers difficult questions", so the panel shows the questions,
# one at a time, and the work that is answering each. Siri-style: the question reveals inside a
# glowing bubble, the answer rises in under it, carousel dots keep count.
QUESTIONS = [  # (what I'm doing, the question, the project answering it, one line on how, status, status colour key)
    ("Building", "Will this forecast still hold next year?",
     "Sarungal", "University admission odds, tested on years it never saw.", "Live", "LIVE"),
    ("Learning", "Can a model learn from a whole slide with just one label?",
     "MSI from pathology", "Multiple-instance learning on whole-slide images, with no pixel annotations.",
     "Learning project", "ACC"),
    ("Leading", "What do a factory's sensors know about a failed tyre?",
     "Tyode", "Designed to trace machine and sensor data to every tyre.", "Pilot planned", "ACC"),
]
CYCLE = 18  # seconds for all three questions: six each, time to read


HERO_LINE = "Messy data, few labels, noisy sensors. That's the kind of problem I keep coming back to."


ROLE, PLACE = "2nd year Computer Science undergraduate", "Colombo, Sri Lanka"


def hero() -> str:
    h = 440
    defs, bg = stage(W, h, spot=(0.82, 0.05), sweep_to=560)
    gx, gy, gw, gh = 556, 44, 244, 352          # the question console, on glass
    bx, by, bw, bh = gx + 16, gy + 62, gw - 32, 122   # question bubble
    cxr, cyr = bx + bw / 2, by + bh / 2
    ring = T["ring"]
    defs += (f'<linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{T["panel"][0]}" stop-opacity="{T["panel"][1]}"/>'
             f'<stop offset="1" stop-color="{T["panel"][0]}" stop-opacity="{T["panel"][2]}"/></linearGradient>'
             f'<linearGradient id="ring" gradientUnits="userSpaceOnUse" x1="{bx}" y1="{by}" x2="{bx + bw}" y2="{by + bh}">'
             f'<stop offset="0" stop-color="{ring[0]}"/><stop offset=".5" stop-color="{ring[1]}"/><stop offset="1" stop-color="{ring[2]}"/>'
             f'<animateTransform attributeName="gradientTransform" type="rotate" from="0 {cxr} {cyr}" to="360 {cxr} {cyr}" '
             f'dur="6s" repeatCount="indefinite"/></linearGradient>'
             )
    bubble_fill = T["bubble"]
    panel = [
        f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="22" fill="url(#glass)"/>',
        text(gx + 20, gy + 38, "Right now", 15, TXT, 700, ls=-0.1),
        text(gx + gw - 34, gy + 38, "live", 12, SUB, 500, "end", ls=0),
        f'<circle cx="{gx + gw - 24}" cy="{gy + 34}" r="4" fill="{LIVE}"><animate attributeName="opacity" '
        f'values="1;.25;1" dur="2.6s" repeatCount="indefinite"/></circle>',
        # the bubble: soft halo + crisp gradient edge, both slowly turning
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="18" fill="{bubble_fill}" stroke="url(#ring)" stroke-width="1.5"/>',
    ]
    for i, (doing, q, name, how, status, key) in enumerate(QUESTIONS):
        delay = i * CYCLE / len(QUESTIONS)
        lines = wrap(q, 15, bw - 32)
        qtext = "".join(text(bx + 16, by + 52 + j * 20, ln, 15, TXT, 600, ls=-0.15) for j, ln in enumerate(lines))
        status_col = LIVE if key == "LIVE" else T["rows"][i]
        ay = by + bh + 40
        how_lines = wrap(how, 12.5, bw - 4)
        how_svg = "".join(text(bx + 2, ay + 22 + j * 17, ln, 12.5, SUB, 400, ls=0)
                          for j, ln in enumerate(how_lines))
        sy = ay + 58 + (len(how_lines) - 2) * 17
        panel.append(
            f'<g class="q q{i}" style="animation-delay:{delay:.2f}s">'
            + text(bx + 16, by + 28, doing, 11.5, T["rows"][i], 700, ls=0.3)
            + f'<clipPath id="type{i}"><rect class="ty" style="animation-delay:{delay:.2f}s" x="{bx}" y="{by}" '
              f'width="{bw}" height="{bh}"/></clipPath><g clip-path="url(#type{i})">{qtext}</g>'
            + f'<g class="an" style="animation-delay:{delay:.2f}s">'
            + f'<path d="M{bx + 4} {ay - 13}v7a4 4 0 0 0 4 4h6" fill="none" stroke="{SUB}" stroke-width="1.5" stroke-linecap="round"/>'
            + text(bx + 20, ay, name, 17, TXT, 700, ls=-0.2) + how_svg
            + f'<circle cx="{bx + 6}" cy="{sy}" r="3.5" fill="{status_col}"/>'
            + text(bx + 16, sy + 4, status, 12, status_col, 600, ls=0) + "</g></g>")
    # carousel dots
    for i in range(len(QUESTIONS)):
        x = gx + gw / 2 + (i - 1) * 14
        panel.append(f'<circle cx="{x}" cy="{gy + gh - 22}" r="3.2" fill="{SUB}" fill-opacity=".35"/>')
        panel.append(f'<circle class="q q{i}" style="animation-delay:{i * CYCLE / len(QUESTIONS):.2f}s" cx="{x}" '
                     f'cy="{gy + gh - 22}" r="3.2" fill="{T["rows"][i]}"/>')
    third = 100 / len(QUESTIONS)
    css = (BASE_CSS
           + f".q{{opacity:0;animation:cyc {CYCLE}s infinite}}.q0{{opacity:1}}"
           f"@keyframes cyc{{0%{{opacity:0}}3%{{opacity:1}}{third - 3:.1f}%{{opacity:1}}{third:.1f}%{{opacity:0}}100%{{opacity:0}}}}"
           f".ty{{transform-box:fill-box;transform-origin:left center;animation:ty {CYCLE}s infinite}}"
           f"@keyframes ty{{0%{{transform:scaleX(0)}}12%{{transform:scaleX(1)}}100%{{transform:scaleX(1)}}}}"
           f".an{{animation:an {CYCLE}s infinite}}"
           f"@keyframes an{{0%,12%{{opacity:0;transform:translateY(6px)}}17%,100%{{opacity:1;transform:none}}}}")
    body = [
        bg,
        metal(56, 112, "Dananji Sendanayake", 44),
        # subtitle in two parts with a thin vertical rule between them
        text(57, 146, ROLE, 15.5, ACC, 600, ls=0),
        f'<line x1="{57 + measure(ROLE, 15.5) + 14:.1f}" x2="{57 + measure(ROLE, 15.5) + 14:.1f}" y1="133" y2="150" '
        f'stroke="{ACC}" stroke-opacity=".55" stroke-width="1.2"/>',
        text(57 + measure(ROLE, 15.5) + 26, 146, PLACE, 15.5, ACC, 600, ls=0),
        text(56, 214, "I like models that", 34, TXT, 700),
        text(56, 256, "hold up in the real world.", 34, "url(#pg)", 700),
        para(56, 306, HERO_LINE, 15, T["ink2"], 450, lh=1.6),
    ] + panel
    qa = "; ".join(f"{q} {name}: {how} ({status.lower()})" for _, q, name, how, status, _ in QUESTIONS)
    return svg(W, h, "\n".join(body),
               "Dananji Sendanayake. 2nd year Computer Science undergraduate, Colombo, Sri Lanka. I like models that hold up in the real "
               f"world. {HERO_LINE} Right now: {qa}.",
               css, defs)


# ---------------------------------------------------------------- page-level pieces (light + dark)

def button(lbl: str, theme: str, primary=False, w=130) -> str:
    p, h = PAGE[theme], 44
    if primary:
        body = (f'<rect width="{w}" height="{h}" rx="22" fill="{p["primary"]}"/>'
                + text(w / 2, 28, lbl, 15, p["primary_text"], 600, "middle", ls=0))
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
        f'<line x1="{x0}" x2="{x1}" y1="{ymid + 96}" y2="{ymid + 96}" stroke="#000" stroke-opacity=".12"/>',
        f'<line x1="{lx:.1f}" x2="{lx:.1f}" y1="{ymid - 96}" y2="{ymid + 96}" stroke="#000" stroke-opacity=".18" stroke-dasharray="2 5"/>',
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
        f'<line x1="48" x2="{W - 48}" y1="310" y2="310" stroke="#000" stroke-opacity=".1"/>',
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
        f'<circle cx="{tx}" cy="{ty}" r="22" fill="none" stroke="#000" stroke-opacity=".35" stroke-width="1.5"/>'
        f'<rect x="{tx - 9}" y="{ty - 48}" width="18" height="8" rx="2" fill="{ACC}"/></g>',
        text(tx + 64, ty + 4, "one label,", 12, SUB, 500, ls=0),
        text(tx + 64, ty + 20, "survives the press", 12, SUB, 500, ls=0),
        f'<line x1="{x0}" x2="{x1}" y1="{y}" y2="{y}" stroke="#000" stroke-opacity=".18" stroke-width="2"/>',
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
        mol.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="#000" stroke-opacity=".5" stroke-width="3"/>')
    for x, y in atoms:
        ox, oy = cx + (x - cx) * 1.6, cy + (y - cy) * 1.6
        mol.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{ox:.1f}" y2="{oy:.1f}" stroke="#000" stroke-opacity=".25" stroke-width="3"/>'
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

# (group, [(name, icon file in tools/icons or None for a drawn glyph)])
TECH = [
    ("Languages", [("Python", "python-original"), ("TypeScript", "typescript-original"), ("JavaScript", "javascript-original"),
                   ("Java", "java-original"), ("SQL", None)]),
    ("Machine learning", [("PyTorch", "pytorch-original"), ("scikit-learn", "scikitlearn-original"), ("NumPy", "numpy-original"),
                          ("pandas", "pandas-original")]),
    ("Web & backend", [("Next.js", "nextjs-original"), ("NestJS", "nestjs-original"), ("PostgreSQL", "postgresql-original"),
                       ("PWAs", "pwa")]),
    ("Hardware & cloud", [("ESP32", "espressif"), ("MQTT", "mqtt"), ("AWS", "amazonwebservices-original-wordmark"),
                          ("visionOS", "apple-original"), ("Git", "git-original")]),
]
# no logos for these, so they stay as chips under the grid
METHODS = ["Forecasting", "Calibration", "Multiple-instance learning", "Walk-forward validation",
           "pdfplumber", "PyMuPDF"]
ICONS = Path(__file__).resolve().parent / "icons"   # Simple Icons (CC0), see icons/SOURCE.md
DB_GLYPH = ('<g fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round">'
            '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/>'
            '<path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/></g>')


BRAND = {  # icon: (light theme, dark theme)
    "python": ("#3776AB", "#5b9bd5"), "typescript": ("#3178C6", "#4b9cf0"), "javascript": ("#F7DF1E", "#F7DF1E"),
    "java-cup": ("#5382A1", "#7fb0d6"), None: ("#4169E1", "#7b9cff"),
    "pytorch": ("#EE4C2C", "#ff6a4d"), "scikitlearn": ("#F7931E", "#F7931E"), "numpy": ("#4D77CF", "#4DABCF"),
    "pandas": ("#150458", "#e70488"), "nextdotjs": ("#000000", "#ffffff"), "nestjs": ("#E0234E", "#ff4d6d"),
    "postgresql": ("#4169E1", "#7b9cff"), "pwa": ("#5A0FC8", "#a78bfa"), "espressif": ("#E7352C", "#ff5a4f"),
    "mqtt": ("#660066", "#d06fd0"), "amazonwebservices": ("#FF9900", "#FF9900"), "apple": ("#000000", "#ffffff"),
    "git": ("#F05032", "#ff6b4f"),
}


# Java's own cup is Oracle's trademark and isn't in Simple Icons: a plain steaming cup in Java's colours.
JAVA_GLYPH = ('<g fill="none" stroke="{steam}" stroke-width="1.7" stroke-linecap="round">'
              '<path d="M9.5 1.8c-1.6 1.4 1.4 2.6-.2 4.6"/><path d="M13.6 2.8c-1.2 1.1 1.1 2-.1 3.6"/></g>'
              '<path d="M4 9.5h13.2V14a5.6 5.6 0 0 1-5.6 5.6H9.6A5.6 5.6 0 0 1 4 14z" fill="{cup}"/>'
              '<path d="M17.2 11h1.4a2.6 2.6 0 0 1 0 5.2h-2" fill="none" stroke="{cup}" stroke-width="1.8" stroke-linecap="round"/>'
              '<path d="M3 22h15" stroke="{cup}" stroke-width="1.8" stroke-linecap="round"/>')


def is_dark() -> bool:
    return T["TXT"] != THEME["light"]["TXT"]


def brand(icon: str | None) -> str:
    return BRAND[icon][1 if is_dark() else 0]


COLOR_ICONS = ICONS / "color"   # full-colour originals (Devicon, MIT), see icons/SOURCE.md
# a few originals are drawn in near-black; on graphite they get their usual on-dark colours
DARK_SWAP = {
    "apple-original": [("<svg ", '<svg fill="#ffffff" ')],
    "pandas-original": [("#130754", "#ffffff")],
    "amazonwebservices-original-wordmark": [("#252f3e", "#ffffff")],
    "java-original": [("#0074BD", "#5fb2ff"), ("#EA2D2E", "#ff6b6b")],
}


def color_logo(name: str, x: float, y: float, size: float) -> str:
    """Embed an original multi-colour logo as a data URI, so its own ids and gradients stay isolated."""
    src = (COLOR_ICONS / f"{name}.svg").read_text(encoding="utf-8")
    if is_dark():
        for a, b in DARK_SWAP.get(name, []):
            src = src.replace(a, b, 1 if a == "<svg " else -1)
    data = base64.b64encode(src.encode()).decode()
    return (f'<image x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" '
            f'href="data:image/svg+xml;base64,{data}"/>')


def logo(name: str | None, x: float, y: float, size: float, color: str) -> str:
    """A brand icon placed with its top-left at (x, y): the full-colour original when there is one,
    otherwise a 24x24 Simple Icons path in the brand colour."""
    if name and (COLOR_ICONS / f"{name}.svg").exists():
        return color_logo(name, x, y, size)
    k = size / 24
    if name is None:
        inner = DB_GLYPH.format(c=color)
    elif name == "java-cup":
        inner = JAVA_GLYPH.format(cup=color, steam="#ED8B00" if T["STAGE"] == THEME["light"]["STAGE"] else "#f5a623")
    else:
        src = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
        d = src.split('<path d="', 1)[1].split('"', 1)[0]
        inner = f'<path d="{d}" fill="{color}"/>'
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.4f})">{inner}</g>'


def technologies() -> str:
    x0, tile, gap = 236, 92, 10
    y = 148
    rows, n = [], 0
    for gi, (group, items) in enumerate(TECH):
        if gi:
            rows.append(f'<line x1="48" x2="{W - 48}" y1="{y - 16}" y2="{y - 16}" stroke="{T["line"][0]}" stroke-opacity="{T["line"][1]}"/>')
        rows.append(text(48, y + tile / 2 + 5, group, 15, TXT, 600, ls=0))
        for i, (name, icon) in enumerate(items):
            x = x0 + i * (tile + gap)
            n += 1
            rows.append(
                f'<g class="late" style="animation-delay:{0.2 + n * 0.05:.2f}s">'
                f'<rect x="{x}" y="{y}" width="{tile}" height="{tile}" rx="20" fill="url(#tileg)" '
                f'stroke="{T["line"][0]}" stroke-opacity="{T["line"][1]}"/>'
                + logo(icon, x + tile / 2 - 16, y + 15, 32, brand(icon) if icon in BRAND else "")
                + text(x + tile / 2, y + tile - 15, name, 12, T["ink2"], 500, "middle", ls=0)
                + "</g>")
        y += tile + 32
    # methods and data tools: no logos, so plain chips
    rows.append(f'<line x1="48" x2="{W - 48}" y1="{y - 16}" y2="{y - 16}" stroke="{T["line"][0]}" stroke-opacity="{T["line"][1]}"/>')
    rows.append(text(48, y + 22, "Methods & data", 15, TXT, 600, ls=0))
    x, ch = x0, 34
    for it in METHODS:
        w = measure(it, 13.5) + 30
        if x + w > W - 48:
            x, y = x0, y + ch + 10
        rows.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{ch}" rx="{ch / 2}" '
                    f'fill="{T["chip"][0]}" fill-opacity="{T["chip"][1]}" stroke="{T["line"][0]}" stroke-opacity="{T["line"][1]}"/>')
        rows.append(text(x + 15, y + 22, it, 13.5, TXT, 500, ls=0))
        x += w + 8
    h = y + ch + 44
    defs, bg = stage(W, h, spot=(0.95, 0.0), sweep_to=420)
    defs += (f'<linearGradient id="tileg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{T["tile"][0]}" stop-opacity="{T["tile"][1]}"/>'
             f'<stop offset="1" stop-color="{T["tile"][0]}" stop-opacity="{T["tile"][2]}"/></linearGradient>')
    body = [bg, metal(48, 78, "The toolkit.", 36),
            text(48, 108, "What I use day to day.", 16, SUB)] + rows
    lbl = ("Core technologies. " + ". ".join(f"{g}: {', '.join(n for n, _ in i)}" for g, i in TECH)
           + ". Methods and data: " + ", ".join(METHODS) + ".")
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


FOOTER_LINE = "A product, a research idea, or a problem worth losing sleep over."


EMAIL = "dananjisendanayake@gmail.com"
REACH_LINES = ("Messy data, noisy sensors, or a model that breaks in the wild.",
               "I'm always up for that conversation.")
REACH_LINE = " ".join(REACH_LINES)


def footer() -> str:
    """Reach out: one line, and the address itself as the button."""
    h = 326
    defs, bg = stage(W, h, spot=(0.5, 1.1), sweep_to=W)
    bw = measure(EMAIL, 16) + 96
    body = [bg,
            metal(W / 2, 132, "Let's talk.", 58, anchor="middle"),
            *[text(W / 2, 172 + i * 24, ln, 17, SUB, 400, "middle", ls=0)
              for i, ln in enumerate(REACH_LINES)],
            f'<rect x="{W / 2 - bw / 2:.1f}" y="230" width="{bw:.1f}" height="50" rx="25" fill="{T["btn"]}"/>',
            text(W / 2 - 12, 261, EMAIL, 16, T["btn_text"], 600, "middle", ls=0),
            f'<path d="M{W / 2 + bw / 2 - 30:.1f} 250l5 5-5 5" fill="none" stroke="{T["btn_text"]}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round"/>']
    return svg(W, h, "\n".join(body), f"Let's talk. {REACH_LINE} Email {EMAIL}.", BASE_CSS, defs, gap=0)


# ---------------------------------------------------------------- project links

LINKS = {  # name: (eyebrow, headline line 1, headline line 2, one line, link text)
    "tyode": ("TYODE  ·  I LEAD THE TEAM", "Every tyre, traced.", "Every defect, explained.",
              "Retrofit IoT and AI for tyre factories.", "tyode.com"),
    "sarungal": ("SARUNGAL  ·  LIVE", "Know where your", "Z-score can take you.",
                 "Admission odds for every state university course.", "Visit the website"),
}


def link_card(name: str) -> str:
    """Half-width card that is one big link: eyebrow, two-line headline, a line, and the link itself."""
    eyebrow, l1, l2, line, cta = LINKS[name]
    w, h = HALF, 214
    defs, bg = stage(w, h, spot=(0.95, 0.0), r=24, sweep_to=w)
    cw = measure(cta, 15) + 52
    body = [bg,
            text(32, 46, eyebrow, 11, ACC, 700, ls=1.4),
            metal(32, 86, l1, 25),
            text(32, 118, l2, 25, "url(#pg)", 700),
            text(32, 148, line, 13.5, SUB, 400, ls=0),
            f'<rect x="32" y="166" width="{cw:.1f}" height="32" rx="16" fill="{T["btn"]}"/>',
            text(48, 187, cta, 14, T["btn_text"], 600, ls=0),
            # an up-right arrow
            f'<path d="M{32 + cw - 26:.1f} 188l8-8m-6 0h6v6" fill="none" stroke="{T["btn_text"]}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round"/>']
    return svg(w, h, "\n".join(body), f"{eyebrow.title()}. {l1} {l2} {line} {cta}.", BASE_CSS, defs, gap=0)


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


def themed(draw):
    """Wrap a card so write() renders it once per GitHub theme."""
    def per_theme(theme: str) -> str:
        use(theme)
        return draw()
    return per_theme


def bold(draw):
    """Every card: black with a lavender glow, the same in both GitHub themes."""
    def per_theme(theme: str) -> str:
        use("bold")
        return draw()
    return per_theme


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, metavar="DIR",
                    help="write an activity card from fake data into DIR (for local previews only)")
    args = ap.parse_args()

    write(ASSETS, "hero", bold(hero))
    write(ASSETS, "work", lambda th: section("Selected work.", "Built, shipped, and measured.", th))
    write(ASSETS, "projects/sarungal", themed(sarungal))
    write(ASSETS, "projects/msi", themed(msi))
    write(ASSETS, "projects/tyode", themed(tyode))
    write(ASSETS, "projects/labforge", themed(labforge))
    write(ASSETS, "links/tyode", bold(lambda: link_card("tyode")))
    write(ASSETS, "links/sarungal", bold(lambda: link_card("sarungal")))
    write(ASSETS, "tech", bold(technologies))
    write(ASSETS, "footer", bold(footer))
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
    write(out, "activity", themed(lambda: activity(weekly(cal), cal["totalContributions"], dt.date.today())))
    print(f"wrote activity card to {out}")


if __name__ == "__main__":
    main()
