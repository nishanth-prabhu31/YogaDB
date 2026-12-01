import time
from html import escape

import streamlit as st

from common import DIFFICULTY, TYPE_COLOR, TYPE_LABEL, badge, chips, db, queries, setup_page, type_chip

setup_page("Practice")

slug = st.query_params.get("slug")
practice = queries.practice_by_slug(db(), slug) if slug else None

if practice is None:
    st.title("Practice")
    if slug:
        st.warning("That practice was not found. Pick one below.")
    everything = queries.browse(db())
    chosen = st.selectbox("Choose a practice", everything, index=None, placeholder="Start typing a name…",
                          format_func=lambda r: f"{r['name_en']}  ·  {r['name_sa'] or ''}")
    if chosen:
        st.query_params["slug"] = chosen["slug"]
        st.rerun()
    st.stop()

info = queries.practice_details(db(), practice["id"])

# Navigation -----------------------------------------------------------------------------
near = queries.neighbours(db(), practice["id"])
n1, n2, n3, _ = st.columns([1, 1, 1, 3])
if n1.button("Previous", icon=":material/arrow_back:", width="stretch"):
    st.query_params["slug"] = near["prev_slug"]
    st.rerun()
if n2.button("Random", icon=":material/casino:", width="stretch"):
    st.query_params["slug"] = queries.random_slug(db())
    st.rerun()
if n3.button("Next", icon=":material/arrow_forward:", width="stretch"):
    st.query_params["slug"] = near["next_slug"]
    st.rerun()

# Header: picture on the left, names and summary on the right ------------------------------------
color = TYPE_COLOR[practice["type"]]
pic_col, head_col = st.columns([2, 3], gap="large")
with pic_col:
    image = info["image"]
    if image:
        credit = (f'{escape(image["author"])} · {escape(image["licence"])} · '
                  f'<a href="{escape(image["source_url"])}" target="_blank" rel="noopener">source</a>')
        if image["inherited"]:
            credit = f"Picture of the base pose, {escape(image['image_of'])}. " + credit
        st.markdown(f'<figure class="figure"><img src="{escape(image["url"])}" alt="{escape(image["alt_text"])}" '
                    f'referrerpolicy="no-referrer"><figcaption>{credit}</figcaption></figure>', unsafe_allow_html=True)
        others = [m for m in info["media"] if m["url"] != image["url"]]
        if others:
            st.markdown('<div class="thumbs">' + "".join(
                f'<a href="{escape(m["source_url"])}" target="_blank" rel="noopener" '
                f'title="{escape(m["alt_text"])}: {escape(m["author"])}, {escape(m["licence"])}">'
                f'<img src="{escape(m["url"])}" alt="{escape(m["alt_text"])}" referrerpolicy="no-referrer"></a>'
                for m in others) + "</div>", unsafe_allow_html=True)
            with st.expander("Other picture credits"):
                for m in others:
                    st.caption(f"{m['alt_text']}: {m['author']}, {m['licence']}")
    else:
        st.markdown(f'<div class="nopic" style="--c:{color}"><div><b>{escape(practice["name_en"][:1])}</b>'
                    "No openly licensed picture found yet.</div></div>", unsafe_allow_html=True)

with head_col:
    st.title(practice["name_en"])
    names = []
    if practice["name_sa"]:
        names.append(escape(practice["name_sa"]))
    if practice["name_kn"]:
        names.append(f'<span class="kn" lang="kn">{escape(practice["name_kn"])}</span>')
    if names:
        st.markdown(f'<p class="names">{" ".join(names)}</p>', unsafe_allow_html=True)
    st.markdown(type_chip(practice["type"]) + " " + chips([DIFFICULTY[practice["difficulty"]]]
                + [c["name"] for c in info["categories"]]), unsafe_allow_html=True)
    if practice["parent_slug"]:
        st.page_link("views/practice.py", label=f"Variation of {practice['parent_name']}",
                     query_params={"slug": practice["parent_slug"]}, icon=":material/subdirectory_arrow_right:")
    st.write(practice["description"])

    hold = practice["hold_seconds"] or practice.get("suggested_minutes") and practice["suggested_minutes"] * 60 or 30
    if st.button(f"Practise along: {hold // 60} min" if hold >= 120 else f"Practise along: {hold} s hold",
                 icon=":material/timer:", type="primary"):
        bar = st.progress(0.0, text="Settle in…")
        for second in range(hold + 1):
            bar.progress(second / hold, text=f"{hold - second} s left · breathe slowly")
            time.sleep(1)
        bar.progress(1.0, text="Done. Release gently.")
        st.balloons()

main, side = st.columns([3, 2], gap="large")

# Left: how to do it and safety ----------------------------------------------------------------
with main:
    st.subheader("How to do it")
    if info["steps"]:
        st.markdown("".join(
            f'<p class="step"><span class="stepnum">{s["step_no"]}</span><span>{escape(s["instruction"])}</span></p>' for s in info["steps"]),
            unsafe_allow_html=True)
        st.caption("Steps rewritten in our own words from the AYUSH Common Yoga Protocol.")
    else:
        st.markdown('<p class="muted">No steps recorded for this practice yet. Learn it from a qualified teacher.</p>',
                    unsafe_allow_html=True)

    st.subheader("Safety")
    if not info["rules"] and not info["inherited"]:
        st.markdown(f'{badge("no known rule")} <span class="muted">No rule in this database for any condition. '
                    "This does not mean it is safe for everyone.</span>", unsafe_allow_html=True)
    for r in info["rules"]:
        st.markdown(
            f'<div class="rule"><div class="head">{badge(r["severity"])}<span class="cond">{escape(r["condition"])}</span></div>'
            f'<p class="note">{escape(r["note"])}</p>'
            f'<span class="cite">{escape(r["source"])}, {escape(r["locator"] or "")}</span></div>',
            unsafe_allow_html=True)
    if info["inherited"]:
        with st.expander(f"Rules that reach it through its parent or categories ({len(info['inherited'])})"):
            for r in info["inherited"]:
                origin = (f"inherited from {r['from_practice']}" if r["rule_level"] == "ancestor"
                          else f"category rule ({r['from_category']})")
                st.markdown(
                    f'<div class="rule"><div class="head">{badge(r["severity"])}<span class="cond">{escape(r["condition"])}</span>'
                    f'<span class="cite">{escape(origin)}</span></div><p class="note">{escape(r["note"])}</p>'
                    f'<span class="cite">{escape(r["locator"] or "")}</span></div>', unsafe_allow_html=True)

    if info["benefits"]:
        st.subheader("Benefits noted by the source")
        st.markdown(chips([b["name"] for b in info["benefits"]]), unsafe_allow_html=True)
        st.caption(f"From: {info['benefits'][0]['source']}")

# Right: facts, family and links ---------------------------------------------------------------
with side:
    facts = [("Type", TYPE_LABEL[practice["type"]])]
    if practice["limb_sa"]:
        facts.append(("Limb of yoga", f"{practice['limb_sa']} ({practice['limb_en'].lower()}), limb {practice['limb_position']}"))
    if practice["tradition"]:
        facts.append(("Tradition", practice["tradition"]))
    subtype = {
        "asana": [("Position", practice["position"]),
                  ("Hold", f"{practice['hold_seconds']} s" if practice["hold_seconds"] else None),
                  ("Gaze", practice["drishti"])],
        "pranayama": [("Breath ratio", practice["breath_ratio"]), ("Rounds", practice["rounds"]),
                      ("Breath retention", "yes" if practice["uses_kumbhaka"] else "no")],
        "mudra": [("Mudra group", practice["mudra_group"])],
        "bandha": [("Lock region", practice["lock_region"])],
        "kriya": [("Cleansing group", practice["shatkarma"]), ("Cleanses", practice["cleanses"])],
        "meditation": [("Focus", practice["focus"]),
                       ("Suggested time", f"{practice['suggested_minutes']} min" if practice["suggested_minutes"] else None)],
    }[practice["type"]]
    facts += [(k, v) for k, v in subtype if v not in (None, "")]
    st.markdown('<dl class="facts">' + "".join(
        f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k, v in facts) + "</dl>", unsafe_allow_html=True)

    tree = queries.variation_tree(db(), practice["id"])
    if len(tree) > 1:
        st.subheader("Family")
        for node in tree:
            indent = " " * node["depth"]
            label = f"{indent}{'└ ' if node['depth'] else ''}{node['name_en']}"
            if node["id"] == practice["id"]:
                st.markdown(f'<p class="tree here">{escape(label)}</p>', unsafe_allow_html=True)
            else:
                st.page_link("views/practice.py", label=label, query_params={"slug": node["slug"]})

    link_titles = {("preparatory", "in"): "Prepares with", ("preparatory", "out"): "Prepares for",
                   ("counter_pose", "out"): "Counter-pose for", ("counter_pose", "in"): "Counter-poses"}
    for (kind, direction), title in link_titles.items():
        group = [l for l in info["links"] if l["link_type"] == kind and l["direction"] == direction]
        if group:
            st.markdown(f"**{title}**")
            for l in group:
                st.page_link("views/practice.py", label=l["name_en"], query_params={"slug": l["slug"]}, help=l["note"])

    if info["body_parts"]:
        st.markdown("**Body parts**")
        st.markdown(chips([f"{b['action']} · {b['name']}" for b in info["body_parts"]]), unsafe_allow_html=True)
    if info["chakras"]:
        st.markdown("**Chakras**")
        st.markdown(chips([f"{c['name_sa']} ({c['role']})" for c in info["chakras"]]), unsafe_allow_html=True)
    if info["props"]:
        st.markdown("**Props**")
        for p in info["props"]:
            st.markdown(f"- {p['name']} ({'needed' if p['is_required'] else 'optional'}): {p['purpose']}")
    if info["texts"]:
        st.markdown("**Described in**")
        for t in info["texts"]:
            ref = f", {t['verse_ref']}" if t["verse_ref"] else ""
            st.markdown(f"- *{t['title']}*{ref} ({t['era']})")
    if info["sequences"]:
        st.markdown("**Part of**")
        for s in info["sequences"]:
            st.page_link("views/sequences.py", label=s["name"], query_params={"seq": s["slug"]})
    with st.expander(f"Other names ({len(info['aliases'])})"):
        st.write(", ".join(a["alias_text"] for a in info["aliases"]))
