import streamlit as st

from common import DIFFICULTY, TYPE_LABEL, cards, db, queries, setup_page

setup_page("Explore")
st.title("Explore")
st.markdown('<p class="lede">Narrow the list with any mix of filters. Choose a row to open the practice.</p>',
            unsafe_allow_html=True)

options = queries.filter_options(db())
ANY = "Any"


def pick(column, label, items, fmt):
    choice = column.selectbox(label, [None, *items], format_func=lambda x: ANY if x is None else fmt(x))
    return choice


wanted = st.query_params.get("type")
practice_type = st.pills("Kind", list(TYPE_LABEL), format_func=lambda t: TYPE_LABEL[t],
                         default=wanted if wanted in TYPE_LABEL else None)
if practice_type:
    st.query_params["type"] = practice_type
elif "type" in st.query_params:
    del st.query_params["type"]

c2, c3, c4 = st.columns(3)
category = pick(c2, "Category", options["categories"], lambda c: c["name"])
body_part = pick(c3, "Body part", options["body_parts"], lambda b: b["name"])
chakra = pick(c4, "Chakra", options["chakras"], lambda c: f"{c['name_sa']} ({c['name_en'].lower()})")

c5, c6, c7, c8 = st.columns(4)
tradition = pick(c5, "Tradition", options["traditions"], lambda t: t["name"])
difficulty = pick(c6, "Difficulty", list(DIFFICULTY), lambda d: DIFFICULTY[d])
sort = c7.selectbox("Sort by", list(queries.SORTS))
base_only = c8.toggle("Base practices only", help="Hide variations (practices that have a parent).")

rows = queries.browse(
    db(), practice_type=practice_type, base_only=base_only, sort=sort,
    category_id=category["id"] if category else None,
    body_part_id=body_part["id"] if body_part else None,
    chakra_id=chakra["id"] if chakra else None,
    tradition_id=tradition["id"] if tradition else None,
    difficulty=difficulty,
)

top, view_col = st.columns([3, 1], vertical_alignment="center")
top.markdown(f"**{len(rows)}** practice{'s' if len(rows) != 1 else ''}")
view = view_col.segmented_control("View", ["Cards", "Table"], default="Cards", label_visibility="collapsed")
if not rows:
    st.info("No practice matches every filter. Set one of them back to Any.")
    st.stop()

if view != "Table":
    shown = st.session_state.get("explore_shown", 24)
    st.markdown(cards(rows[:shown]), unsafe_allow_html=True)
    if len(rows) > shown:
        st.write("")
        if st.button(f"Show more ({len(rows) - shown} left)", icon=":material/expand_more:"):
            st.session_state["explore_shown"] = shown + 24
            st.rerun()
    st.stop()

table = [{
    "Name": r["name_en"],
    "Sanskrit": r["name_sa"] or "—",
    "Kannada": r["name_kn"] or "—",
    "Type": TYPE_LABEL[r["type"]],
    "Variation of": r["parent_name"] or "—",
    "Variations": r["variation_count"],
    "Difficulty": DIFFICULTY[r["difficulty"]],
    "Tradition": r["tradition"] or "—",
} for r in rows]

# Drop a column when no row in the current result has a value for it.
empty = [col for col in table[0] if all(row[col] in ("—", 0) for row in table)]
table = [{k: v for k, v in row.items() if k not in empty} for row in table]

event = st.dataframe(table, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                     height=min(36 * len(table) + 40, 620))
selected = event.selection.rows
if selected:
    st.switch_page("views/practice.py", query_params={"slug": rows[selected[0]]["slug"]})
