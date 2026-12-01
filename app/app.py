"""Yoga KB: Streamlit entry point. Run from the repository root:  streamlit run app/app.py"""

import streamlit as st

from common import disclaimer

st.set_page_config(page_title="Yoga KB", page_icon="🪷", layout="wide")

pages = {
    "Knowledge base": [
        st.Page("views/home.py", title="Home", icon=":material/spa:", default=True),
        st.Page("views/explore.py", title="Explore", icon=":material/grid_view:"),
        st.Page("views/search.py", title="Search", icon=":material/search:"),
        st.Page("views/practice.py", title="Practice", icon=":material/self_improvement:"),
        st.Page("views/sequences.py", title="Sequences", icon=":material/format_list_numbered:"),
    ],
    "Safety": [
        st.Page("views/checker.py", title="Condition checker", icon=":material/health_and_safety:"),
    ],
}

navigation = st.navigation(pages)
navigation.run()

with st.sidebar:
    disclaimer()
