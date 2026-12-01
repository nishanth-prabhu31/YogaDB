import streamlit as st

from common import cards, db, queries, setup_page

setup_page("Search")
st.title("Search")
st.markdown('<p class="lede">Any name works: English, Sanskrit with or without diacritics, Devanagari or Kannada. '
            "Spaces, hyphens and accents are ignored, so <em>vrksasana</em>, <em>Vṛkṣāsana</em> and "
            "<em>Vriksha-asana</em> all meet in the same place.</p>", unsafe_allow_html=True)

text = st.text_input("Name", value=st.query_params.get("q", ""), placeholder="Try: sirsasana, cobra, ತಾಡಾಸನ")
if text:
    st.query_params["q"] = text
results = queries.search(db(), text) if text.strip() else []

if text.strip() and not results:
    st.info("No practice has a name containing that. Try a shorter part of the name.")
if results:
    st.caption(f"{len(results)} match{'es' if len(results) != 1 else ''}, best first")
    st.markdown(cards(results), unsafe_allow_html=True)
