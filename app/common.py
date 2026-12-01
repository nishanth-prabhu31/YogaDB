"""Shared pieces for every page: the database connection, the stylesheet and small renderers.

Any text that comes from the database is passed through html.escape() before it is placed
inside an HTML snippet, so a stray '<' in the data can never break or inject into the page.
"""

import sys
from html import escape
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repos import queries  # noqa: E402
from repos.db import connect  # noqa: E402

SEVERITY_ORDER = ("avoid", "modify", "caution", "no known rule")
SEVERITY_HELP = {
    "avoid": "Do not practise it with this condition.",
    "modify": "Practise only the adapted version described.",
    "caution": "Practise with care, or ask an expert first.",
    "no known rule": "No rule in this database. This does not mean it is safe.",
}
TYPE_LABEL = {"asana": "Asana", "pranayama": "Pranayama", "mudra": "Mudra",
              "bandha": "Bandha", "kriya": "Kriya", "meditation": "Meditation"}
DIFFICULTY = {1: "Gentle", 2: "Steady", 3: "Advanced"}
# One colour per practice type, used for chips, card edges and the Home tiles.
TYPE_COLOR = {"asana": "#1f6466", "pranayama": "#2563a8", "mudra": "#7b3fa0",
              "bandha": "#a2550f", "kriya": "#2f7a46", "meditation": "#4146a6"}
TYPE_BLURB = {"asana": "Postures", "pranayama": "Breathing", "mudra": "Gestures and seals",
              "bandha": "Energy locks", "kriya": "Cleansing", "meditation": "Stillness"}


@st.cache_resource(show_spinner=False)
def _connection():
    return connect()


def db():
    """The shared read-only connection; reopened if the server dropped it."""
    conn = _connection()
    if conn.closed or conn.broken:
        _connection.clear()
        conn = _connection()
    return conn


CSS = """
<style>
:root {
  --ink: #18292a;
  --ink-soft: #3d5254;
  --teal: #1f6466;
  --teal-wash: #e3eeee;
  --line: #d3dede;
  --avoid: #a3261b;   --avoid-bg: #fbe9e7;
  --modify: #8a5300;  --modify-bg: #fcf1df;
  --caution: #6b5d00; --caution-bg: #f7f3d6;
  --none: #45585a;    --none-bg: #eaefef;
}
.block-container { max-width: 1180px; padding-top: 2.2rem; }

/* ---- Home hero ---- */
.hero { display: grid; grid-template-columns: 1.25fr 1fr; gap: 0; border-radius: 14px; overflow: hidden;
        background: #173f40; color: #f1f6f5; margin-bottom: 1.6rem; }
.hero .copy { padding: 2.2rem 2.2rem 2rem; display: flex; flex-direction: column; justify-content: center; }
.hero h1 { color: #fff; font-size: clamp(2rem, 4vw, 3rem); margin: 0 0 .6rem; letter-spacing: -0.02em; }
.hero p { color: #cfe2df; font-size: 1.05rem; line-height: 1.6; max-width: 46ch; margin: 0 0 1.2rem; }
.hero .stat { display: flex; gap: 1.6rem; flex-wrap: wrap; }
.hero .stat b { display: block; font-size: 1.6rem; color: #f6b26b; font-variant-numeric: tabular-nums; }
.hero .stat span { font-size: .85rem; color: #a9c7c3; }
.hero .pic { position: relative; min-height: 300px; background: #f4f8f7; }
.hero .pic img { position: absolute; inset: 0 0 64px 0; width: 100%; height: calc(100% - 64px); object-fit: contain; padding: 1.2rem; }
.hero .pic .tag { position: absolute; left: 1rem; bottom: 1rem; right: 1rem; background: rgba(10,30,31,.78);
                  padding: .6rem .8rem; border-radius: 10px; font-size: .9rem; }
.hero .pic .tag a { color: #fff; font-weight: 700; text-decoration: none; }
.hero .pic .tag small { display: block; color: #a9c7c3; font-size: .72rem; margin-top: .15rem; }
@media (max-width: 760px) { .hero { grid-template-columns: 1fr; } }

/* ---- Type tiles ---- */
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: .8rem; margin: .4rem 0 1.4rem; }
.tile { display: block; padding: 1rem 1.1rem; border-radius: 12px; color: #fff !important; text-decoration: none !important;
        background: var(--c); transition: transform 220ms cubic-bezier(.22,1,.36,1), box-shadow 220ms; }
.tile:hover { transform: translateY(-3px); box-shadow: 0 6px 14px rgba(0,0,0,.18); }
.tile b { display: block; font-size: 1.7rem; font-variant-numeric: tabular-nums; line-height: 1.1; }
.tile span { font-weight: 600; }
.tile small { display: block; opacity: .85; font-size: .8rem; }

/* ---- Practice cards ---- */
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 1rem; margin-top: .6rem; }
.card { display: flex; flex-direction: column; background: #fff; border-radius: 12px; overflow: hidden;
        border: 1px solid var(--line); text-decoration: none !important; color: var(--ink) !important;
        transition: transform 220ms cubic-bezier(.22,1,.36,1), box-shadow 220ms, border-color 220ms; }
.card:hover { transform: translateY(-4px); box-shadow: 0 8px 16px rgba(24,41,42,.12); border-color: var(--c); }
.card .img { aspect-ratio: 4 / 3; background: color-mix(in oklab, var(--c) 12%, #fff); display: grid; place-items: center; overflow: hidden; }
.card .img img { width: 100%; height: 100%; object-fit: cover; }
.card .img .glyph { font-family: serif; font-size: 2.6rem; color: var(--c); opacity: .55; }
.card .body { padding: .65rem .8rem .8rem; border-top: 3px solid var(--c); flex: 1; }
.card .name { font-weight: 700; line-height: 1.25; }
.card .sa { font-size: .85rem; color: var(--ink-soft); margin: .1rem 0 .45rem; }
.card .meta { display: flex; gap: .35rem; flex-wrap: wrap; }
.tchip { display: inline-block; padding: .05rem .5rem; border-radius: 999px; font-size: .74rem; font-weight: 600;
         color: var(--c); background: color-mix(in oklab, var(--c) 13%, #fff); }
.dchip { display: inline-block; padding: .05rem .5rem; border-radius: 999px; font-size: .74rem; color: var(--ink-soft); background: #eef2f2; }

/* ---- Practice page picture ---- */
.figure { margin: 0 0 1rem; border-radius: 12px; overflow: hidden; border: 1px solid var(--line); background: #fff; }
.figure img { width: 100%; max-height: 460px; object-fit: contain; background: #f3f6f6; display: block; }
.figure figcaption { padding: .5rem .8rem; font-size: .8rem; color: var(--ink-soft); }
.figure figcaption a { color: var(--teal); }
.thumbs { display: flex; gap: .5rem; flex-wrap: wrap; margin: -.4rem 0 1rem; }
.thumbs a img { width: 84px; height: 64px; object-fit: cover; border-radius: 8px; border: 1px solid var(--line); }
.nopic { aspect-ratio: 4 / 3; border-radius: 12px; display: grid; place-items: center; text-align: center;
         background: color-mix(in oklab, var(--c) 12%, #fff); color: var(--c); padding: 1rem; margin-bottom: 1rem; }
.nopic b { font-family: serif; font-size: 3rem; display: block; opacity: .6; }

h1, h2, h3 { text-wrap: balance; letter-spacing: -0.01em; color: var(--ink); }
h1 { font-weight: 600; }
p, li { text-wrap: pretty; }
.lede { font-size: 1.08rem; color: var(--ink-soft); max-width: 68ch; line-height: 1.6; margin: -0.4rem 0 1.4rem; }
.muted { color: var(--ink-soft); font-size: 0.92rem; }
.names { color: var(--ink-soft); font-size: 1.05rem; margin: -0.6rem 0 1rem; }
.names .kn { margin-left: .6rem; }

.badge { display: inline-block; padding: .12rem .6rem; border-radius: 999px; font-size: .8rem;
         font-weight: 600; line-height: 1.5; white-space: nowrap; border: 1px solid transparent; }
.badge.avoid   { color: var(--avoid);   background: var(--avoid-bg);   border-color: #f1c4be; }
.badge.modify  { color: var(--modify);  background: var(--modify-bg);  border-color: #efd3a6; }
.badge.caution { color: var(--caution); background: var(--caution-bg); border-color: #e6dc9c; }
.badge.none    { color: var(--none);    background: var(--none-bg);    border-color: var(--line); font-weight: 500; }
.chip { display: inline-block; padding: .08rem .55rem; margin: 0 .3rem .3rem 0; border-radius: 999px;
        font-size: .82rem; color: var(--teal); background: var(--teal-wash); }

.rule { padding: .7rem .9rem; margin-bottom: .55rem; border: 1px solid var(--line); border-radius: 8px;
        background: #fff; }
.rule .head { display: flex; gap: .6rem; align-items: center; flex-wrap: wrap; }
.rule .cond { font-weight: 600; color: var(--ink); }
.rule .note { margin: .3rem 0 .15rem; color: var(--ink); }
.rule .cite { font-size: .82rem; color: var(--ink-soft); }

.tree { list-style: none; padding-left: 0; margin: 0; }
.tree li { padding: .2rem 0; }
.tree .here { font-weight: 700; color: var(--teal); }

.block-container p.step { display: flex; gap: .5rem; margin: 0 0 .55rem; }
.stepnum { display: inline-block; min-width: 1.6rem; font-variant-numeric: tabular-nums; color: var(--teal); font-weight: 700; }

.legend { display: flex; flex-wrap: wrap; gap: .5rem 1.2rem; margin: .4rem 0 1rem; font-size: .88rem; color: var(--ink-soft); }

/* Detail-page facts list */
.facts { display: grid; grid-template-columns: max-content 1fr; gap: .35rem 1rem; margin: 0 0 1rem; font-size: .95rem; }
.facts dt { color: var(--ink-soft); }
.facts dd { margin: 0; color: var(--ink); }

@media (prefers-reduced-motion: no-preference) {
  .rule, .badge { transition: background-color 180ms cubic-bezier(.22,1,.36,1); }
}
</style>
"""


def type_chip(kind: str) -> str:
    return f'<span class="tchip" style="--c:{TYPE_COLOR[kind]}">{escape(TYPE_LABEL[kind])}</span>'


def practice_href(slug: str) -> str:
    from urllib.parse import quote
    return f"practice?slug={quote(slug)}"


def cards(rows: list[dict]) -> str:
    """A grid of clickable practice cards. Every value from the database is escaped."""
    out = []
    for r in rows:
        color = TYPE_COLOR[r["type"]]
        if r.get("image_url"):
            picture = f'<img src="{escape(r["image_url"])}" alt="" loading="lazy" referrerpolicy="no-referrer">'
        else:
            picture = f'<span class="glyph">{escape(r["name_en"][:1])}</span>'
        meta = type_chip(r["type"])
        if r.get("difficulty"):
            meta += f'<span class="dchip">{escape(DIFFICULTY[r["difficulty"]])}</span>'
        out.append(
            f'<a class="card" style="--c:{color}" href="{escape(practice_href(r["slug"]))}" target="_self">'
            f'<div class="img">{picture}</div><div class="body"><div class="name">{escape(r["name_en"])}</div>'
            f'<div class="sa">{escape(r.get("name_sa") or "")}</div><div class="meta">{meta}</div></div></a>')
    return '<div class="cards">' + "".join(out) + "</div>"


def setup_page(title: str) -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def badge(label: str | None) -> str:
    label = label or "no known rule"
    css = "none" if label == "no known rule" else label
    return f'<span class="badge {escape(css)}" title="{escape(SEVERITY_HELP.get(label, ""))}">{escape(label)}</span>'


def chips(values: list[str]) -> str:
    return "".join(f'<span class="chip">{escape(v)}</span>' for v in values)


def legend() -> None:
    st.markdown('<div class="legend">' + "".join(
        f"<span>{badge(s)} {escape(SEVERITY_HELP[s])}</span>" for s in SEVERITY_ORDER) + "</div>",
        unsafe_allow_html=True)


def practice_page_link(slug: str, label: str, key_hint: str = "") -> None:
    st.page_link("views/practice.py", label=label, query_params={"slug": slug})


def disclaimer() -> None:
    st.caption("Educational database project, not medical advice. Ask a qualified professional before "
               "starting any practice if you have a health condition.")
