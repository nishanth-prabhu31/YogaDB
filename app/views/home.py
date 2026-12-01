from datetime import date
from html import escape

import streamlit as st

from common import TYPE_BLURB, TYPE_COLOR, TYPE_LABEL, db, practice_href, queries, setup_page

setup_page("Home")

rows = {r["practice_type"]: r for r in queries.counts(db())}
total = rows.get("TOTAL", {"total": 0, "variation_count": 0})
day = date.today().toordinal() % max(queries.featured_count(db()), 1)
pick = queries.featured(db(), day)

picture = ""
if pick:
    picture = (
        f'<div class="pic"><img src="{escape(pick["image_url"])}" alt="{escape(pick["name_en"])}" referrerpolicy="no-referrer">'
        f'<div class="tag">Practice of the day · <a href="{escape(practice_href(pick["slug"]))}" target="_self">'
        f'{escape(pick["name_en"])}</a> <span style="color:#cfe2df">{escape(pick["name_sa"] or "")}</span>'
        f'<small>Picture: {escape(pick["author"])}, {escape(pick["licence"])}</small></div></div>')

st.markdown(
    f'<section class="hero"><div class="copy"><h1>Yoga KB</h1>'
    f"<p>Every yoga practice we could source, in one database, with one question at its heart: "
    f"<em>given my health conditions, what should I avoid, modify or do with care?</em></p>"
    f'<div class="stat"><div><b>{total["total"]}</b><span>practices</span></div>'
    f'<div><b>{total["variation_count"]}</b><span>variations</span></div>'
    f'<div><b>6</b><span>kinds of practice</span></div></div></div>{picture}</section>',
    unsafe_allow_html=True)

a, b, c, _ = st.columns([1, 1.4, 1, 1.6])
if a.button("Surprise me", icon=":material/casino:", type="primary", width="stretch"):
    st.switch_page("views/practice.py", query_params={"slug": queries.random_slug(db())})
if b.button("Check my conditions", icon=":material/health_and_safety:", width="stretch"):
    st.switch_page("views/checker.py")
if c.button("Search", icon=":material/search:", width="stretch"):
    st.switch_page("views/search.py")

st.subheader("Browse by kind")
st.markdown('<div class="tiles">' + "".join(
    f'<a class="tile" style="--c:{TYPE_COLOR[t]}" href="explore?type={t}" target="_self">'
    f'<b>{rows[t]["total"]}</b><span>{TYPE_LABEL[t]}</span><small>{TYPE_BLURB[t]}</small></a>'
    for t in TYPE_LABEL if t in rows) + "</div>", unsafe_allow_html=True)

st.divider()
st.markdown(
    '<p class="muted">Sources: the Ministry of Ayush <em>Common Yoga Protocol</em> (2022) for every safety rule, '
    "benefit and step; Wikipedia's <em>List of asanas</em> and <em>List of mudras</em> (CC BY-SA 4.0) for names, types "
    "and the texts that first describe them; Wikimedia Commons for photos, each credited with its author and licence; "
    "the <em>yoga-api</em> project for alternative spellings and Flaticon illustrations. Descriptions are written in our own words.</p>",
    unsafe_allow_html=True,
)
