from collections import Counter
from html import escape

import streamlit as st

from common import SEVERITY_ORDER, TYPE_LABEL, badge, db, legend, queries, setup_page

setup_page("Condition checker")
st.title("Condition checker")
st.markdown('<p class="lede">Pick the conditions to check. Every practice gets the strictest label that applies, '
            "with the reason and the page it comes from.</p>", unsafe_allow_html=True)

conditions = queries.filter_options(db())["conditions"]
chosen = st.multiselect("Conditions", conditions, format_func=lambda c: c["name"],
                        placeholder="For example: high blood pressure, knee pain")
legend()

if not chosen:
    st.info("Choose at least one condition to see the labels.")
    st.stop()

rows = queries.condition_check(db(), [c["id"] for c in chosen])
tally = Counter(r["label"] for r in rows)
st.markdown(" · ".join(f"{badge(s)} {tally.get(s, 0)}" for s in SEVERITY_ORDER), unsafe_allow_html=True)

st.caption("AYUSH also advises anyone with a chronic disease, pain or a heart problem to consult a physician or "
           "yoga expert before starting, and not to practise when exhausted, ill or acutely stressed "
           "(Common Yoga Protocol, p. 8).")

show = st.segmented_control("Show", SEVERITY_ORDER, default=["avoid", "modify", "caution"], selection_mode="multi")
types = st.pills("Types", list(TYPE_LABEL), format_func=lambda t: TYPE_LABEL[t], selection_mode="multi")

shown = [r for r in rows if r["label"] in (show or []) and (not types or r["type"] in types)]
if not shown:
    st.markdown('<p class="muted">Nothing to show with these choices.</p>', unsafe_allow_html=True)
    st.stop()


def reason(r: dict) -> str:
    if r["label"] == "no known rule":
        return '<span class="cite">No rule found for the chosen conditions.</span>'
    origin = {"own": "rule for this practice",
              "ancestor": f"inherited from {r['from_practice']}",
              "category": f"applies to every {r['from_category']} practice"}[r["rule_level"]]
    return (f'<p class="note"><strong>{escape(r["condition"])}</strong>: {escape(r["note"])}</p>'
            f'<span class="cite">{escape(origin)} · {escape(r["source"])}, {escape(r["locator"] or "")}</span>')


for r in shown[:150]:
    head, link = st.columns([5, 2], vertical_alignment="top")
    with head:
        st.markdown(f'<div class="rule"><div class="head">{badge(r["label"])}'
                    f'<span class="cond">{escape(r["name_en"])}</span>'
                    f'<span class="cite">{escape(TYPE_LABEL[r["type"]])}</span></div>{reason(r)}</div>',
                    unsafe_allow_html=True)
    with link:
        st.page_link("views/practice.py", label="Open", query_params={"slug": r["slug"]}, icon=":material/arrow_forward:")
if len(shown) > 150:
    st.caption(f"Showing the first 150 of {len(shown)}. Narrow by type to see the rest.")
