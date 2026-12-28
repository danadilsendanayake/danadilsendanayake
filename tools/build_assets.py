#!/usr/bin/env python3
"""Draw every image in the profile README, laid out like a printed manga page.

    python tools/build_assets.py

Slanted panels lock together down the page, shaded with real screentone dots. The skies in
tools/art were drawn by tools/draw_sky.py in the same six colours used here.
A few parts move a little (see MOVES), with CSS only. Standard library only. Text is drawn as shapes from tools/glyphs.json, so it looks the same on
every device. The logos in tools/logos are the originals, from Devicon (MIT), Iconify, Lobe Icons
and the projects themselves; "dark" ones swap near-black for white. They are trademarks of their
owners, and tools with no logo show the name only. Each image comes in light and dark, wide and narrow (phones). If you change words
here, change the matching alt text in README.md.
"""
from __future__ import annotations

import base64
import json
import math
import random
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"

# ---------------------------------------------------------------- content

ROLE, PLACE = "Second-year Computer Science undergraduate", "Colombo, Sri Lanka"
EMAIL = "dananjisendanayake@gmail.com"
ABOUT = ("I like models that hold up in the real world.",
         "Messy data, few labels, noisy sensors. That's the kind of problem I keep coming back to.")
WORK = {  # name, status, headline, detail, link text
    "tyode": ("Tyode", "Site live, pilot planned", "A digital history for every tyre a factory makes.",
              "Many tyre factories still keep records on paper, so tracing one faulty tyre can take days. "
              "Tyode is built to do it in one scan, then use AI to help engineers find the likely cause.", "tyode.com"),
    "sarungal": ("Sarungal", "Live", "Which university courses can I actually get into?",
                 "Students in Sri Lanka enter their exam score and see their chance of getting into each of 260 state university courses. "
                 "It learns from 9 years of official results and is tested on years it never saw.", "Visit the website"),
    "msi": ("MSI from pathology", "Learning project", "Can AI spot a cancer's genetic type from a microscope slide?",
            "That type, called MSI, helps doctors judge if immunotherapy could work. My model looks for it in routine slides, "
            "learning from just one label per slide. On synthetic slides, 82% of the areas it focused on most were the right ones. "
            "Real slide tests are in progress.", "See the code"),
}
TOOLKIT = [
    ("Machine learning", "PyTorch, scikit-learn, LightGBM, Hugging Face, timm, LangGraph, Gemini API"),
    ("Research methods", "Forecasting, calibration, multiple-instance learning, walk-forward validation"),
    ("Data", "NumPy, pandas, Matplotlib, pdfplumber, PyMuPDF"),
    ("Languages", "Python, Java, TypeScript, JavaScript, SQL, HTML, CSS"),
    ("Backend", "FastAPI, Pydantic, Flask, Node.js, NestJS, Spring Boot"),
    ("Frontend", "React, Next.js, Tailwind CSS, Three.js, JavaFX, PWAs"),
    ("Databases", "PostgreSQL, MySQL, MariaDB, SQLite, Prisma"),
    ("Cloud and tools", "Linux, Docker, Git, GitHub Actions, AWS EC2, pytest"),
]
ML_ENDS = "Data"  # a little extra space after this group sets the ML side apart from the building side
CONTACT = "Got a hard problem or a messy dataset? I'd love to hear about it."

# ---------------------------------------------------------------- drawing kit

GLYPHS = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
_defs: list[str] = []
_uid = [0]
_panels = [0]  # drawn so far in this picture, so they can come in one after another
_glyphs: set[str] = set()


def n(v: float) -> str:
    s = f"{v:.1f}"
    return "0" if s in ("0.0", "-0.0") else s.rstrip("0").rstrip(".")


def P(d: str, fill="none", **k) -> str:
    return f'<path d="{d}" fill="{fill}"' + "".join(f' {a.strip("_").replace("_", "-")}="{v}"' for a, v in k.items()) + "/>"


def G(s: str, **k) -> str:
    return "<g" + "".join(f' {a.strip("_").replace("_", "-")}="{v}"' for a, v in k.items()) + f">{s}</g>"


def at(s: str, x: float, y: float, k: float = 1, rot: float = 0, flip=False) -> str:
    r = f" rotate({n(rot)})" if rot else ""
    return f'<g transform="translate({n(x)} {n(y)}){r} scale({-k if flip else k:.3g} {k:.3g})">{s}</g>'


def dot(x, y, r, fill, **k) -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}"' + "".join(f' {a.strip("_").replace("_", "-")}="{v}"' for a, v in k.items()) + "/>"


def width(s: str, size: float, face="s") -> float:
    f = GLYPHS[face]
    return sum(f["g"][c][0] + f["k"].get(s[i:i + 2], 0) for i, c in enumerate(s)) * size / f["em"]


def text(s: str, x: float, y: float, size: float, face="s", fill=None, anchor="start") -> str:
    f = GLYPHS[face]
    k = size / f["em"]
    x -= {"start": 0, "middle": .5, "end": 1}[anchor] * width(s, size, face)
    pen, out = 0, ""
    for i, c in enumerate(s):
        adv, cmds = f["g"][c]
        if cmds:
            gid = f"{face}{ord(c)}"
            if gid not in _glyphs:  # each letter is defined once per image, then reused
                _glyphs.add(gid)
                _defs.append(f'<path id="{gid}" d="{"".join(q[0] + " ".join(map(str, q[1:])) for q in cmds)}"/>')
            out += f'<use href="#{gid}" x="{pen}"/>'
        pen += adv + f["k"].get(s[i:i + 2], 0)
    return f'<g fill="{fill or T["ink"]}" transform="translate({n(x)} {n(y)}) scale({k:.5f} {-k:.5f})">{out}</g>'


def wrap(s: str, size: float, w: float, face="s") -> list[str]:
    lines = [""]
    for word in s.split():
        trial = f"{lines[-1]} {word}".strip()
        if lines[-1] and width(trial, size, face) > w:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def balanced(s, size, w, face="s") -> list[str]:
    """Wrap to the same number of lines, but as evenly as possible, so no word is stranded."""
    k = len(wrap(s, size, w, face))
    while w > 60 and len(wrap(s, size, w - 8, face)) == k and max(width(q, size, face) for q in wrap(s, size, w - 8, face)) <= w - 8:
        w -= 8
    return wrap(s, size, w, face)


def para(s, x, y, size, w, face="s", fill=None, lh=1.32, anchor="start") -> tuple[str, float]:
    """Wrapped text. Returns the drawing and the baseline for whatever comes next."""
    lines = balanced(s, size, w, face)
    return "".join(text(ln, x, y + i * size * lh, size, face, fill, anchor) for i, ln in enumerate(lines)), y + len(lines) * size * lh


# ---------------------------------------------------------------- colours

INK, PAPER, PLUM, DEEP, MAUVE, ROSE, ASH = "#140f1a", "#f7ecdf", "#4c2f5c", "#2f1d3d", "#8a5f86", "#d9a8a4", "#c9b8c4"
THEMES = {
    "light": dict(ink="#17121c", sub="#5b525f", acc="#7d4a76", line="#17121c"),
    "dark": dict(ink="#f4e9dd", sub="#b3a8b4", acc="#dba6a6", line="#f4e9dd"),
}
T: dict = {}

# ---------------------------------------------------------------- ink, panels and screentone


def poly(pts) -> str:
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in pts) + "Z"


def box(x, y, w, h, fill) -> str:
    return P(f"M{n(x)} {n(y)}h{n(w)}v{n(h)}h{n(-w)}Z", fill)


def uid(prefix) -> str:
    _uid[0] += 1
    return f"{prefix}{_uid[0]}"


def panel(pts, inner, bg=None) -> str:
    """A manga panel: a straight-sided shape with its drawing clipped inside."""
    i = uid("p")
    _defs.append(f'<clipPath id="{i}"><path d="{poly(pts)}"/></clipPath>')
    _panels[0] += 1
    return move(G((P(poly(pts), bg) if bg else "") + inner, clip_path=f"url(#{i})") + P(poly(pts), stroke=T["line"], stroke_width=3.5), "enter", round(T["wait"] + (_panels[0] - 1) * .22, 2))


def tone(x0, y0, x1, y1, f, colour, pitch=9) -> str:
    """Screentone: a 45 degree dot screen where f(x, y) from 0 to 1 sets the dot size."""
    d, j, y = "", 0, y0
    while y < y1:
        x = x0 + (pitch / 2 if j % 2 else 0)
        while x < x1:
            r = min(.78, max(0, f(x, y)) ** .5 * .78) * pitch / 1.42
            if r > .55:
                d += f"M{n(x - r)} {n(y)}a{n(r)} {n(r)} 0 1 0 {n(2 * r)} 0a{n(r)} {n(r)} 0 1 0 {n(-2 * r)} 0"
            x += pitch
        y += pitch / 2
        j += 1
    return P(d, colour)


def burst(cx, cy, r0, r1, count, seed, colour, w, a0=0.0, a1=2 * math.pi) -> str:
    """Focus lines, tapering towards the centre."""
    r, d = random.Random(seed), ""
    for i in range(count):
        a = a0 + (a1 - a0) * (i + r.random()) / count
        q, h = r0 * r.uniform(1, 1.7), r.uniform(.3, 1) * w / 2
        c, s = math.cos(a), math.sin(a)
        d += poly([(cx + c * q, cy + s * q), (cx + c * r1 - s * h, cy + s * r1 + c * h), (cx + c * r1 + s * h, cy + s * r1 - c * h)])
    return P(d, colour)


GAP = 14  # clear space under every image
MARGIN = 40  # where text starts and ends in every section, so its edges line up down the page
GUTTER = GAP + 4  # between the border lines of two panels, whichever way they slant (each sits 2 from its image edge)


def gutter(across, along) -> float:
    """How far to move a slanted border sideways so the gap, measured square to it, is GUTTER."""
    return GUTTER * math.hypot(across, along) / along


MOVES = {  # class: (animation, keyframes, anything else). Without them every picture is complete, just still.
    "enter": (".9s cubic-bezier(.2,.7,.2,1) both", "0%{opacity:0;transform:translateY(34px)}", ""),
    "twinkle": ("3.6s ease-in-out infinite", "50%{opacity:.1;transform:scale(.45)}", "transform-box:fill-box;transform-origin:center"),
    "glint": ("4s ease-in-out infinite", "50%{opacity:.1;transform:translateX(9px)}", ""),
    "shoot": ("11s ease-in infinite", "0%,80%{opacity:0;transform:none}83%{opacity:1}90%,100%{opacity:0;transform:translate(-100px,45px)}", ""),
    "roll": ("60s linear infinite", "to{transform:rotate(360deg)}", ""),
    "fill": ("9s cubic-bezier(.2,.7,.2,1) infinite", "0%{transform:scaleX(0)}16%,95%{transform:none}100%{transform:scaleX(0)}", "transform-box:fill-box;transform-origin:left"),
    "bob": ("4.5s ease-in-out infinite", "50%{transform:translateY(-6px)}", ""),
    "scan": ("9s linear infinite", "0%{opacity:0;transform:none}4%,34%{opacity:1}38%,100%{opacity:0;transform:translateY(345px)}", ""),
    "found": ("9s ease-out infinite", "0%,24%{opacity:0}38%,95%{opacity:1}100%{opacity:0}", ""),
    "nudge": ("2.8s ease-in-out infinite", "50%{transform:translate(2.5px,-2.5px)}", ""),
}


def move(s: str, name: str, delay: float = 0) -> str:
    return G(s, class_=name, **({"style": f"animation-delay:{delay}s"} if delay else {}))


def motion(body) -> str:
    """The styles for the moves a picture uses, only for people who have not turned animation off."""
    css = "".join(f"@keyframes {k}{{{frames}}}.{k}{{animation:{k} {how};{more}}}" for k, (how, frames, more) in MOVES.items() if f'class="{k}"' in body)
    return f"<style>@media (prefers-reduced-motion:no-preference){{{css}}}</style>" if css else ""


def night(stars, glints, shot=None) -> str:
    """Stars that twinkle, moonlight that moves on the water and now and then a shooting star."""
    s = "".join(move(P(f"M{x} {y - q}Q{x} {y} {x + q} {y}Q{x} {y} {x} {y + q}Q{x} {y} {x - q} {y}Q{x} {y} {x} {y - q}Z", PAPER), "twinkle", -i * 1.3) for i, (x, y, q) in enumerate(stars))
    s += "".join(move(P(f"M{x} {y}h{w}", stroke=PAPER, stroke_width=2, stroke_linecap="round"), "glint", -i * .9) for i, (x, y, w) in enumerate(glints))
    if shot:
        x, y = shot
        s += G(P(f"M{x} {y}l62-28l-60 31Z", PAPER), class_="shoot", opacity=0)
    return s


def svg(w, h, body, label) -> str:
    h = round(h) + GAP
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}">'
           f"{motion(body)}<defs>{''.join(_defs)}</defs>{body}</svg>\n")
    _defs.clear()
    _glyphs.clear()
    _uid[0] = 0
    _panels[0] = 0
    return out


def fit(s, x, y, w, face="h", fill=None) -> str:
    """Text sized so its ink, not its side spacing, fills a given width exactly."""
    f = GLYPHS[face]
    xs = lambda c: [v for q in f["g"][c][1] for v in q[1:][0::2]]
    left, right = min(xs(s[0])), f["g"][s[-1]][0] - max(xs(s[-1]))
    k = w / (width(s, f["em"], face) - left - right)
    return text(s, x - left * k, y, k * f["em"], face, fill)


LINKEDIN = "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"  # from Simple Icons (CC0)
LOGOS = {f.stem: f.read_bytes() for f in (HERE / "logos").glob("*.svg")}


def logo(name, x, y, size) -> str:
    data = base64.b64encode(LOGOS.get(f"{name} {T['theme']}", LOGOS[name])).decode()
    return f'<image x="{n(x)}" y="{n(y)}" width="{n(size)}" height="{n(size)}" href="data:image/svg+xml;base64,{data}"/>'


def tools_row(items, x, y, size, w, lh, colour) -> tuple[str, float]:
    """Tool names, each after its logo when it has one. Returns the next free baseline."""
    if not any(i in LOGOS for i in items.split(", ")):
        a, end = para(items, x, y, size, w, "s", colour, lh / size)
        return a, end
    space = size * 1.05
    size_of = lambda item: (size * 1.5 if item in LOGOS else 0) + width(item, size)
    names = items.split(", ")
    length = lambda row: sum(size_of(i) + space for i in row) - space

    def splits(rest, k):
        """Every way to cut the tools into k lines that fit, with no tool alone on a line."""
        if k == 1:
            return [[rest]] if length(rest) <= w else []
        return [[rest[:i]] + tail for i in range(2, len(rest) - 1) if length(rest[:i]) <= w for tail in splits(rest[i:], k - 1)]
    options = next(o for o in (splits(names, k) for k in range(1, len(names))) if o)  # as few lines as possible
    rows = min(options, key=lambda o: max(map(length, o)))  # and as even as possible
    s = ""
    for row in rows:
        at_x = x
        for item in row:
            if item in LOGOS:
                s += logo(item, at_x, y - size * .96, size * 1.2)
            s += text(item, at_x + size_of(item) - width(item, size), y, size, "s", colour)
            at_x += size_of(item) + space
        y += lh
    return s, y


def picture(file, x, y, w, h) -> str:
    kind = "png" if file.endswith(".png") else "jpeg"
    data = base64.b64encode((HERE / "art" / file).read_bytes()).decode()
    return f'<image x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" preserveAspectRatio="xMidYMid slice" href="data:image/{kind};base64,{data}"/>'


def arrow(x, y) -> str:
    return move(P(f"M{n(x)} {n(y)}l11-11m-9 0h9v9", stroke=T["acc"], stroke_width=2.4), "nudge")

# ---------------------------------------------------------------- drawings


def art_tyode(_nar=False) -> str:
    cx, cy, R = 120, 330, 300
    dist = lambda x, y: math.hypot(x - cx, y - cy)
    s = tone(0, 0, 480, 330, lambda x, y: .75 * (1 - (dist(x, y) - R) / 190), DEEP, 10)
    s += burst(cx, cy, R + 30, 620, 60, 8, INK, 16, -1.75, .1) + dot(cx, cy, R, INK)
    turn = lambda part: G(move(G(part, transform=f"translate({-cx} {-cy})"), "roll"), transform=f"translate({cx} {cy})")
    tread = ""
    for i in range(120):  # tread blocks and grooves
        a = 2 * math.pi * i / 120
        p = lambda r, da: (cx + math.cos(a + da) * r, cy + math.sin(a + da) * r)
        tread += P(poly([p(R + 14, .006), p(R + 14, .034), p(R - 2, .04), p(R - 2, 0)]), INK)
        tread += P(poly([p(R - 8, .006), p(R - 8, .02), p(R - 25, .042), p(R - 44, .026), p(R - 44, .012), p(R - 25, .028)]), PAPER)
    s += turn(tread) + dot(cx, cy, R - 54, "none", stroke=PAPER, stroke_width=3) + dot(cx, cy, R - 62, "none", stroke=PAPER, stroke_width=1.4)
    s += tone(0, 0, 480, 330, lambda x, y: .55 * max(0, (x - cx + 60) / 220) if R - 128 < dist(x, y) < R - 68 else 0, PAPER, 7)
    s += dot(cx, cy, R - 132, PAPER) + dot(cx, cy, R - 150, MAUVE)
    return s + turn("".join(dot(cx + math.cos(a) * (R - 190), cy + math.sin(a) * (R - 190), 17, INK) for a in (i * math.pi / 4 - 1.45 for i in range(8))))


def slab(x, y, w, h, r, fill, **k) -> str:
    """A box with round corners."""
    return P(f"M{x + r} {y}h{w - 2 * r}a{r} {r} 0 0 1 {r} {r}v{h - 2 * r}a{r} {r} 0 0 1 {-r} {r}h{2 * r - w}a{r} {r} 0 0 1 {-r} {-r}v{2 * r - h}a{r} {r} 0 0 1 {r} {-r}Z", fill, **k)


def phone(rows) -> str:
    """Sarungal on a phone, with the best match popping out. 0, 0 is the top middle.

    Physical Science stream courses, with the chances Sarungal gives a Colombo student with a Z-score of 1.72.
    """
    s = slab(-108, 8, 236, 440, 30, INK) + slab(-118, 0, 236, 440, 30, INK, stroke=PAPER, stroke_width=3)
    s += slab(-105, 13, 210, 414, 19, PAPER) + slab(-26, 21, 52, 9, 4, INK) + picture("sarungal-logo.png", -66, 34, 132, 68)
    for i, (course, chance) in enumerate((("Physical Science", 0.98), ("Industrial Statistics", 0.91), ("Transport & Logistics", 0.15), ("Engineering", 0.05))[:rows]):
        y = 221 + i * 41
        s += text(course, -86, y, 19, "b", INK) + slab(-86, y + 8, 172, 10, 5, ASH) + move(slab(-86, y + 8, round(172 * chance), 10, 5, MAUVE), "fill", round(.25 + i * .2, 2))
    top = slab(-143, 126, 300, 70, 14, INK) + slab(-150, 118, 300, 70, 14, "#fffaf3", stroke=INK, stroke_width=4)
    top += dot(-114, 153, 20, PLUM) + P("M-123 153l7 8l12-15", stroke=PAPER, stroke_width=5, stroke_linecap="round", stroke_linejoin="round")
    top += text("Computer Science", -82, 149, 23, "b", INK) + slab(-82, 160, 212, 12, 6, ASH) + move(slab(-82, 160, 201, 12, 6, PLUM), "fill")
    return s + move(top, "bob")


def art_sarungal(nar=False) -> str:
    x, y, k = (240, 8, .6) if nar else (272, 12, .81)
    s = box(-5, -5, 490, 350, ROSE) + tone(0, 0, 480, 340, lambda a, b: .8 * (math.hypot(a - x, b - 130) - 110) / 190, MAUVE, 10)
    return s + burst(x, 130, 165, 480, 70, 5, PLUM, 13) + at(phone(2 if nar else 4), x, y, k, -6)  # only as many courses as fit whole


def tissue(ground, cell, lumen, stroke) -> str:
    """A stained slide up close: glands ringed with nuclei, and loose tissue between them."""
    r, glands = random.Random(26), []
    for _ in range(4000):
        x, y, q = r.uniform(-20, 490), r.uniform(-20, 350), r.uniform(30, 62)
        if all(math.hypot(x - a, y - b) > (q + c) * 1.06 + 5 for a, b, c, _ in glands):
            glands.append((x, y, q, r.uniform(0, 6.28)))
    edge = lambda g, a, k: g[2] * k * (1 + .13 * math.sin(2 * a + g[3]) + .07 * math.sin(3 * a - g[3] * 2) + .04 * math.sin(5 * a + g[3] * 3))
    ring = lambda g, k, wob=0.0: poly([(g[0] + math.cos(a) * edge(g, a, k) * (1 + wob * math.sin(9 * a + g[3])), g[1] + math.sin(a) * edge(g, a, k) * (1 + wob * math.sin(9 * a + g[3]))) for a in (2 * math.pi * i / 60 for i in range(60))])
    s, nuclei = box(-5, -5, 490, 350, ground), ""

    def nucleus(x, y, a, long, short):
        c, d = math.cos(a), math.sin(a)
        return f"M{n(x - c * long)} {n(y - d * long)}A{n(long)} {n(short)} {n(math.degrees(a))} 1 0 {n(x + c * long)} {n(y + d * long)}A{n(long)} {n(short)} {n(math.degrees(a))} 1 0 {n(x - c * long)} {n(y - d * long)}"
    for _ in range(1080):
        x, y = r.uniform(-5, 485), r.uniform(-5, 345)
        if all(math.hypot(x - g[0], y - g[1]) > edge(g, math.atan2(y - g[1], x - g[0]), 1) + 5 for g in glands):
            nuclei += nucleus(x, y, math.sin(x / 60) + math.cos(y / 50) + r.uniform(-.3, .3), r.uniform(3, 5.5), r.uniform(1.2, 1.9))
    walls = "".join(ring(g, 1) for g in glands)
    for g in glands:
        count = int(2 * math.pi * g[2] / 6.6)
        for i in range(count):
            a = 2 * math.pi * (i + r.uniform(-.2, .2)) / count
            q = edge(g, a, 1) - r.uniform(7, 10)
            nuclei += nucleus(g[0] + math.cos(a) * q, g[1] + math.sin(a) * q, a + r.uniform(-.2, .2), r.uniform(4, 5.6), r.uniform(1.9, 2.6))
    s += P(walls, cell, stroke=stroke, stroke_width=1.6) + P("".join(ring(g, .46, .1) for g in glands), lumen, stroke=stroke, stroke_width=1)
    return s + P(nuclei, INK)


def art_msi(_nar=False) -> str:
    """One label for the whole slide, so the model has to work out which tiles matter."""
    q, ox, oy = 45, 12, 0
    hot = {(4, 1): 1, (5, 1): 1, (4, 2): 1, (5, 2): 1, (3, 2): 1, (5, 3): 1, (6, 2): 1, (4, 3): 1, (1, 4): 1}
    tile = lambda i, j: f"M{ox + i * q} {oy + j * q}h{q}v{q}h{-q}Z"
    _defs.append(f'<clipPath id="hot"><path d="{"".join(tile(*k) for k in hot)}"/></clipPath>')
    grid = "".join(f"M{ox + i * q}-5V345" for i in range(11)) + "".join(f"M-5 {oy + j * q}H490" for j in range(8))
    edges = ""
    for i, j in hot:
        x, y = ox + i * q, oy + j * q
        edges += "".join(d for near, d in (((i, j - 1), f"M{x} {y}h{q}"), ((i, j + 1), f"M{x} {y + q}h{q}"), ((i - 1, j), f"M{x} {y}v{q}"), ((i + 1, j), f"M{x + q} {y}v{q}")) if near not in hot)
    return (tissue(PLUM, "#6d4672", DEEP, INK) + P(grid, stroke=INK, stroke_width=1.2, stroke_opacity=.55)
            + move(G(tissue("#e9c3b4", ROSE, PAPER, "#7d4a76") + P(grid, stroke=INK, stroke_width=1, stroke_opacity=.3), clip_path="url(#hot)")
            + P(edges, stroke=PAPER, stroke_width=4, stroke_linecap="square"), "found")
            + G(box(-5, -34, 490, 34, ROSE).replace("/>", ' fill-opacity=".25"/>') + box(-5, -3, 490, 3, PAPER), class_="scan", opacity=0))

# ---------------------------------------------------------------- the page


def hero(nar):
    label = f"Dananji Sendanayake. {ROLE}, {PLACE}."
    if nar:
        s = fit("DANANJI", MARGIN, 122, 400, fill=PAPER) + fit("SENDANAYAKE", MARGIN, 199, 400, fill=PAPER)
        s += text(ROLE, MARGIN, 236, 20, "b", PAPER) + text(PLACE, MARGIN, 263, 20, "s", ASH)
        return svg(480, 592, panel([(2, 2), (478, 2), (478, 272), (2, 302)], s, INK) + panel([(2, 302 + gutter(30, 476)), (478, 272 + gutter(30, 476)), (478, 590), (2, 590)], picture("moonrise.png", 0, 280, 480, 318) + night([(236, 345, 8), (42, 384, 7), (238, 412, 6)], [(118, 546, 40), (104, 560, 52), (126, 574, 34)])), label)
    s = fit("DANANJI", 40, 169, 556, fill=PAPER) + fit("SENDANAYAKE", 40, 271, 556, fill=PAPER)
    s += text(ROLE, 40, 325, 25, "b", PAPER) + text(PLACE, 40, 357, 25, "s", ASH)
    return svg(1200, 404, panel([(2, 2), (706, 2), (606, 402), (2, 402)], s, INK) + panel([(706 + gutter(100, 400), 2), (1198, 2), (1198, 402), (606 + gutter(100, 400), 402)], picture("moonrise.png", 598, 0, 612, 404) + night([(738, 48, 8), (884, 58, 10), (926, 128, 7), (868, 176, 6), (1166, 34, 7)], [(752, 346, 50), (736, 362, 66), (762, 380, 44)], (950, 20))), label)


def link(label, right):
    """Two of these sit side by side, so their slanted edges make one gutter."""
    def draw(nar):
        w, h, size = (240, 50, 21) if nar else (600, 66, 27)
        g = gutter(8, h - 4) / 2 - 4
        pts = [(8 + g, 2), (w - 2, 2), (w - 2, h - 2), (g, h - 2)] if right else [(2, 2), (w - g, 2), (w - 8 - g, h - 2), (2, h - 2)]
        x = MARGIN + (4 if right else 0)  # its own border slants in a little
        s = (G(P(LINKEDIN, T["ink"]), transform=f"translate({n(x)} {n(h / 2 - size * .5)}) scale({size / 24:.4f})") if right else P(f"M{x} {n(h / 2 - size * .38)}h{n(size * 1.1)}v{n(size * .78)}h{n(-size * 1.1)}Zl{n(size * .55)} {n(size * .42)}l{n(size * .55)} {n(-size * .42)}", stroke=T["ink"], stroke_width=2.2, stroke_linejoin="round"))
        s += text(label, x + size * (1.42 if right else 1.52), h / 2 + size * .35, size, "b") + arrow(w - MARGIN - (11 if right else 16), h / 2 + 6)
        return svg(w, h, panel(pts, s), label)
    return draw


def intro(nar):
    label = " ".join(ABOUT)
    if nar:
        a, _ = para(ABOUT[0], MARGIN, 68, 45, 400, "h", PAPER, 1.06)
        b, _ = para(ABOUT[1], MARGIN, 230, 20.5, 400, "s", T["ink"], 1.38)
        return svg(480, 298, panel([(2, 2), (478, 2), (478, 143), (2, 165)], a, PLUM) + panel([(2, 165 + gutter(22, 476)), (478, 143 + gutter(22, 476)), (478, 296), (2, 296)], b), label)
    a, _ = para(ABOUT[0], MARGIN, 76, 53, 560, "h", PAPER, 1.06)
    b, _ = para(ABOUT[1], 682, 78, 24, 478, "s", T["ink"], 1.38)
    return svg(1200, 170, panel([(2, 2), (654 - gutter(40, 166), 2), (614 - gutter(40, 166), 168), (2, 168)], a, PLUM) + panel([(654, 2), (1198, 2), (1198, 168), (614, 168)], b), label)


# Spacing shared by every project panel, measured between the visible ink of the text.
PAD = MARGIN - 4  # text to the inside of the panel border, on every side
INSET = PAD + 1.75  # the same, to the middle of the border line
TITLE_GAP, QUESTION_GAP, LINK_GAP = 22, 20, 30  # title to question, question to paragraph, paragraph to link
LEADING = 1.5  # paragraph line spacing
SPLIT = 470  # where the wide panels divide: artwork on one side, words on the other


def ink(s, size, face) -> tuple[float, float, float]:
    """Space left of the first letter, height above the baseline and depth below it, from the real outlines."""
    f = GLYPHS[face]
    pts = lambda c, i: [v for q in f["g"][c][1] for v in q[1:][i::2]]
    ys = [v for c in s for v in pts(c, 1)]
    k = size / f["em"]
    return min(pts(s[0], 0)) * k, max(ys) * k, -min(ys) * k


def fill_lines(s, size, w, face="s") -> list[str]:
    """Wrap to the full width, easing in a little when that gives a fuller last line. Never leaves a lone last word."""
    full = wrap(s, size, w, face)
    tries = [t for t in (wrap(s, size, w * (1 - i / 200), face) for i in range(17)) if len(t) == len(full)]
    return max(tries, key=lambda t: (" " in t[-1], min(.4, width(t[-1], size, face) / w)))


def block(lines, x, top, size, face, colour, lh) -> tuple[str, float]:
    """Lines whose ink starts at top. Returns the drawing and where its ink ends."""
    y = top + ink(lines[0], size, face)[1]
    s = "".join(text(ln, x, y + i * size * lh, size, face, colour) for i, ln in enumerate(lines))
    return s, y + (len(lines) - 1) * size * lh + ink(lines[-1], size, face)[2]


def project(key, art, art_right=False, middle=150, reach=330):
    """middle and reach: where the drawing grows from, and how much of its height shows, in a taller wide panel."""
    name, status, question, detail, cta = WORK[key]
    label = f"{name}. {status}. {question} {detail} {cta}."

    def words(x, right, top, title, q, d, st, link, one_line):
        w = right - x
        heads = wrap(name.upper(), title, w - width(status, st, "b") - 14, "h")  # the title shares its first line with the status
        heads = heads[:1] + ([" ".join(heads[1:])] if heads[1:] else [])
        base = top + ink(heads[0], title, "h")[1]
        s = "".join(text(ln, x - ink(ln, title, "h")[0], base + i * title * .92, title, "h") for i, ln in enumerate(heads))
        s += text(status, right, base, st, "b", T["acc"], "end")
        y = base + (len(heads) - 1) * title * .92 + TITLE_GAP
        if one_line:
            q = min(q, 100 * w / width(question, 100, "b") - .01)
        a, y = block(balanced(question, q, w, "b"), x, y, q, "b", None, 1.22)
        b, y = block(fill_lines(detail, d, w), x, y + QUESTION_GAP, d, "s", T["sub"], LEADING)
        c, end = block([cta], x, y + LINK_GAP, link, "b", T["acc"], 1)
        return s + a + b + c + arrow(x + width(cta, link, "b") + 9, y + LINK_GAP + ink(cta, link, "b")[1]), end

    def draw(nar):
        if nar:
            x, right, drop = 2 + INSET, 478 - INSET, 38
            title = min(66, 100 * 432 / width(name.upper(), 100, "h"))
            y0 = 206 + gutter(drop, 476)  # the slanted top border, at its left end
            top = y0 - drop * (x - 2) / 476 + INSET * math.hypot(drop, 476) / 476
            s, end = words(x, right, top, title, 23, 20.5, 19.5, 22, False)
            b = round(end + INSET)
            return svg(480, b + 2, panel([(2, 2), (478, 2), (478, 206 - drop), (2, 206)], art(nar), MAUVE)
                       + panel([(2, y0), (478, y0 - drop), (478, b), (2, b)], s), label)
        title, lean, b, top = 80 if len(name) < 12 else 54, 70, 330, 2 + INSET
        for _ in range(8):  # the height sets the slant, the slant sets the text width, and that sets the height
            tall = b - 2
            clear = INSET * math.hypot(lean, tall) / tall
            if art_right:
                near = top + ink(name.upper(), title, "h")[1] - ink(status, 21, "b")[1]  # top of the status label
                x, right = 2 + INSET, 1200 - SPLIT - 14 + lean * (near - 2) / tall - clear
            else:
                x, right = SPLIT + 14 - lean * (top - 2) / tall + clear, 1198 - INSET
            s, end = words(x, right, top, title, 26, 21.5, 21, 23, True)
            b = round(end + INSET)
        g, k = gutter(lean, b - 2), max(1, b / reach)  # taller panels get a larger drawing
        e = SPLIT + 14
        if art_right:
            e = 1200 - e
            body = panel([(2, 2), (e, 2), (e + lean, b), (2, b)], s) + panel([(e + g, 2), (1198, 2), (1198, b), (e + lean + g, b)], at(art(), 728 - middle * (k - 1), 0, k), MAUVE)
        else:
            body = panel([(2, 2), (e - g, 2), (e - lean - g, b), (2, b)], at(art(), -middle * (k - 1), 0, k), MAUVE) + panel([(e, 2), (1198, 2), (1198, b), (e - lean, b)], s)
        return svg(1200, b + 2, body, label)
    return draw


def toolkit(nar):
    label = "Toolkit. " + " ".join(f"{g}: {i}." for g, i in TOOLKIT)
    if nar:
        head = tone(200, 0, 480, 130, lambda x, y: max(0, (x - 260) / 190), MAUVE, 10) + text("TOOLKIT", MARGIN - 1, 82, 66, "h", PAPER)
        s, y = "", 191
        for g, items in TOOLKIT:
            row, end = tools_row(items, MARGIN, y + 31, 20, 400, 31, T["sub"])
            s += text(g, MARGIN, y, 21, "b") + row
            y = end + (27 if g == ML_ENDS else 13)
        y -= 6
        return svg(480, y + 2, panel([(2, 2), (478, 2), (478, 102), (2, 124)], head, INK) + panel([(2, 124 + gutter(22, 476)), (478, 102 + gutter(22, 476)), (478, y), (2, y)], s), label)
    s, y = "", 56
    for g, items in TOOLKIT:
        row, end = tools_row(items, 508, y, 20, 1200 - MARGIN - 508, 28, T["sub"])
        s += text(g, 308, y, 21.5, "b") + row
        y = end + (34 if g == ML_ENDS else 18)
    b = end - 28 + 4 + PAD + 2  # as far below the last logos as the first ones are from the top
    size = (b - 2 * MARGIN) / width("TOOLKIT", 1, "h")
    head = tone(0, 0, 280, b, lambda x, y: .75 * (x - 60 + (y / b) * 74) / 215, MAUVE, 10) + G(text("TOOLKIT", 0, 0, size, "h", PAPER), transform=f"translate({n(MARGIN + size * .69)} {n(b - MARGIN)}) rotate(-90)")
    g = gutter(74, b - 2)
    return svg(1200, b + 2, panel([(2, 2), (276 - g, 2), (202 - g, b), (2, b)], head, INK) + panel([(276, 2), (1198, 2), (1198, b), (202, b)], s), label)


def contact(nar):
    label = f"Let's talk. {CONTACT} Email {EMAIL}."
    if nar:
        s, y = block(fill_lines(CONTACT, 20.5, 400), MARGIN, 329, 20.5, "s", ASH, 1.38)
        s = fit("LET'S TALK", MARGIN, 306, 316, fill=PAPER) + s + fit(EMAIL, MARGIN, y + 46, 400, "b", PAPER) + box(MARGIN, y + 57, 400, 3, ROSE)
        return svg(480, y + 98, panel([(2, 2), (478, 2), (478, 172), (2, 200)], picture("moonset-close.png", 0, 0, 480, 202) + night([(64, 46, 7), (152, 82, 6), (224, 38, 8), (372, 36, 6)], [], (250, 24))) + panel([(2, 200 + gutter(28, 476)), (478, 172 + gutter(28, 476)), (478, y + 96), (2, y + 96)], s, INK), label)
    s = picture("moonset.png", 0, 0, 1200, 272) + night([(560, 42, 8), (704, 84, 7), (836, 44, 9), (1078, 36, 7)], [(938, 238, 56), (926, 250, 74)], (880, 22)) + fit("LET'S TALK", 40, 112, 406, fill=PAPER)
    s += text(CONTACT, 40, 153, 21.4, "s", PAPER) + text(EMAIL, 40, 204, 32, "b", PAPER) + box(40, 215, width(EMAIL, 32, "b"), 3, ROSE)
    return svg(1200, 272, panel([(2, 2), (1198, 2), (1198, 270), (2, 270)], s), label)


SCENES = {
    "hero": hero, "link-email": link("Email", False), "link-linkedin": link("LinkedIn", True), "intro": intro,
    "tyode": project("tyode", art_tyode, reach=314), "sarungal": project("sarungal", art_sarungal, art_right=True, middle=272), "msi": project("msi", art_msi),
    "toolkit": toolkit, "contact": contact,
}


WAIT = {"hero": 0, "link-email": .35, "link-linkedin": .45, "intro": .55}  # seconds, so the page comes in from the top


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for theme, colours in THEMES.items():
        T.update(colours, theme=theme)
        for name, draw in SCENES.items():
            T["wait"] = WAIT.get(name, .8)
            for nar in (False, True):
                (ASSETS / f"{name}-{theme}{'-narrow' if nar else ''}.svg").write_text(draw(nar), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
