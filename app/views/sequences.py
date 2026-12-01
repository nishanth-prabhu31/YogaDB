from html import escape

import streamlit as st

from common import TYPE_LABEL, db, queries, setup_page

setup_page("Sequences")
st.title("Sequences")
st.markdown('<p class="lede">Ordered series of practices. Each step is a weak entity: it only exists as '
            "position N of its sequence. Total time is derived from the steps, never stored.</p>",
            unsafe_allow_html=True)

all_sequences = queries.sequences(db())
wanted = st.query_params.get("seq")
index = next((i for i, s in enumerate(all_sequences) if s["slug"] == wanted), 0)
seq = st.selectbox("Sequence", all_sequences, index=index, format_func=lambda s: s["name"])
st.query_params["seq"] = seq["slug"]

minutes, seconds = divmod(seq["total_seconds"], 60)
st.markdown(f"**{seq['item_count']} steps · about {minutes} min {seconds:02d} s**"
            + (f" · {seq['tradition']}" if seq["tradition"] else ""))
st.write(seq["description"])
st.caption(f"Source: {seq['source']}")

for item in queries.sequence_items(db(), seq["id"]):
    num, body = st.columns([1, 12], vertical_alignment="center")
    num.markdown(f'<span class="stepnum" style="font-size:1.3rem">{item["position"]}</span>', unsafe_allow_html=True)
    with body:
        st.page_link("views/practice.py", label=f"{item['name_en']}  ·  {item['name_sa'] or ''}",
                     query_params={"slug": item["slug"]})
        detail = f"{TYPE_LABEL[item['type']]} · {item['hold_seconds']} s"
        if item["cue"]:
            detail += f" · {item['cue']}"
        st.markdown(f'<p class="muted" style="margin-top:-.6rem">{escape(detail)}</p>', unsafe_allow_html=True)
