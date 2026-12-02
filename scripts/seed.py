"""Load the knowledge base: raw sources (data/raw) + hand-written data (data/curated) -> PostgreSQL.

The whole load runs in ONE transaction after emptying every table, so it is safe to re-run and
either everything loads or nothing does. Any unknown slug, condition or category name stops the
load with an error instead of being skipped silently.

Usage: python scripts/seed.py [ENV_VAR_WITH_DSN]   (default PG_DSN, the schema owner)
"""

import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

import psycopg
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from raw_sources import RAW, strip_wiki_markup, wikipedia_rows, yoga_api_rows  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CURATED = ROOT / "data" / "curated"

# Texts counted as classical hatha sources when deciding a pose's tradition.
CLASSICAL = {"AS", "BaH", "DU", "GhS", "GS", "HAP", "HR", "HY", "HYP", "JP", "PSV", "ShS", "ST", "V", "VM", "VS"}
DESCRIBED_RE = re.compile(r"(\d+)(?:st|nd|rd|th) C\.\s+([A-Za-z]+)\b(?:\s*([0-9][0-9.:–-]*[0-9]))?")

TABLES = ["media", "category_contra", "contraindication", "practice_text", "practice_prop", "practice_benefit",
          "practice_chakra", "practice_body_part", "practice_category", "practice_link", "sequence_item", "sequence",
          "step", "alias", "asana", "pranayama", "mudra", "bandha", "kriya", "meditation", "practice",
          "condition", "prop", "chakra", "benefit", "body_part", "category", "tradition", "limb", "source_text", "source"]


class SeedError(Exception):
    pass


# Small helpers ------------------------------------------------------------------------

def load_json(name: str) -> dict:
    return json.loads((CURATED / name).read_text(encoding="utf-8"))


def norm_key(text: str) -> str:
    """Python twin of the alias.norm_key column, so matching here agrees with the database."""
    table = str.maketrans("āīūṛṝḷḹṅñṭḍṇśṣṃṁḥ", "aiurrllnntdnssmmh", " -'")
    return text.lower().translate(table)


def slugify(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def clean_name(text: str) -> str:
    """'Siddhasana (men)' -> 'Siddhasana'."""
    return re.sub(r"\s*\([^)]*\)", "", text).strip(" ,;")


def devanagari_to_kannada(text: str) -> str | None:
    """Both scripts share the same Unicode layout, so each letter moves by a fixed offset.
    Returns None if any character has no Kannada partner, rather than guessing."""
    out = []
    for ch in text:
        code = ord(ch)
        if 0x0900 <= code <= 0x097F:
            target = chr(code + 0x0380)
            if unicodedata.category(target) == "Cn":   # unassigned in the Kannada block
                return None
            out.append(target)
        else:
            out.append(ch)
    return "".join(out)


def need(mapping: dict, key: str, what: str):
    if key not in mapping:
        raise SeedError(f"unknown {what}: {key!r}")
    return mapping[key]


# Building the practice list -----------------------------------------------------------

def parse_source_texts() -> list[dict]:
    """The abbreviation key printed above the Wikipedia table (AS = Ahirbudhnya Samhita, ...)."""
    wikitext = json.loads((RAW / "wikipedia_list_of_asanas.json").read_text(encoding="utf-8"))["parse"]["wikitext"]
    block = wikitext[wikitext.index("{{colbegin}}"):wikitext.index("{{colend}}")]
    texts = []
    for line in block.splitlines():
        m = re.match(r"\*\s*(\w+)\s*=\s*(.+)$", line.strip())
        if not m:
            continue
        abbrev, rest = m.group(1), m.group(2)
        rest = re.sub(r"\{\{efn\|.*", "", rest)           # drop the footnote on the PL line
        parts = [p.strip() for p in strip_wiki_markup(rest).rsplit(",", 1)]
        title, era = (parts[0], parts[1]) if len(parts) == 2 else (parts[0], "late 20th to 21st century")
        century = re.search(r"(\d+)(?:st|nd|rd|th) century", era)
        year = re.search(r"\b(1\d{3})\b", era)
        sort_century = int(century.group(1)) if century else (int(year.group(1)) // 100 + 1 if year else 21)
        texts.append({"abbrev": abbrev, "title": title, "era": era, "sort_century": sort_century})
    return texts


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def describe_wiki_row(row: dict, name_en: str, position: str, text_titles: dict) -> str:
    spine = " ".join(row["spine"].lower().replace(",", " ").split())
    article = "an" if position[0] in "aeiou" else "a"
    sentence = f"{name_en} pose: {article} {position} asana"
    if spine:
        sentence += f" with a {spine}"
    sentence += "."
    if row["meditation"]:
        sentence += " The Wikipedia list marks it as suitable for meditation."
    # The earliest dated description on the row (the lines are not always in date order).
    found = sorted(DESCRIBED_RE.finditer(row["described"]), key=lambda m: int(m.group(1)))
    if found:
        first = found[0]
        title = text_titles.get(first.group(2))
        sentence += f" Earliest description on the Wikipedia list: {ordinal(int(first.group(1)))} century"
        sentence += f", {title}." if title else "."
    return sentence


def wiki_tradition(described: str) -> str:
    abbrevs = {m.group(2) for m in DESCRIBED_RE.finditer(described)}
    if abbrevs & CLASSICAL:
        return "Classical hatha yoga"
    if "TK" in abbrevs:
        return "Krishnamacharya lineage"
    if "LoY" in abbrevs:
        return "Iyengar yoga"
    return "Modern postural yoga"


def build_practices(curated: dict, text_titles: dict) -> list[dict]:
    """Return one dict per practice: Wikipedia rows first, then Yin variants, then curated rows."""
    overrides = curated["wiki_position_overrides"]
    practices = []
    for row in wikipedia_rows():
        names = [clean_name(n) for n in row["names"] if "(variant)" not in n]
        slug = slugify(names[0])
        if slug in curated["wiki_skip"]:
            continue
        english = [clean_name(e) for e in row["english"] if not e.startswith("(")]
        types = [t.strip().lower() for t in row["type"].split(",")]
        first = types[0]
        position = overrides.get(slug) or {"inversion": "inverted", "reclining": None}.get(first, first)
        if position is None:
            raise SeedError(f"reclining pose {slug} needs a position override")
        categories = set()
        for t in types:
            categories.add({"inversion": "inversion", "squatting": None, "reclining": position}.get(t, t))
        spine = row["spine"].lower()
        for word, cat in (("forward", "forward bend"), ("backbend", "backbend"), ("twist", "twist")):
            if word in spine:
                categories.add(cat)
        if row["meditation"]:
            categories.add("meditative")
        categories.update(curated["wiki_extra_categories"].get(slug, []))
        categories.discard(None)
        difficulty = 3 if ("balancing" in types or position == "inverted") else 2 if ({"backbend", "twist"} & categories) else 1
        devanagari = [d for d in row["devanagari"] if d]
        texts = []
        for m in DESCRIBED_RE.finditer(row["described"]):
            if m.group(2) in text_titles:
                texts.append({"abbrev": m.group(2), "verse_ref": m.group(3)})
        practices.append({
            "slug": slug, "name_en": english[0] if english else names[0], "name_sa": names[0],
            "devanagari": devanagari[0] if devanagari else None,
            "type": "asana", "parent": curated["wiki_parent"].get(slug),
            "tradition": wiki_tradition(row["described"]), "difficulty": difficulty,
            "categories": sorted(categories), "subtype": {"position": position},
            "aliases": names + english + devanagari + curated["wiki_extra_aliases"].get(slug, []),
            "description": describe_wiki_row(row, english[0] if english else names[0], position, text_titles),
            "texts": texts, "source_key": "wiki_asanas", "yin": row["yin"],
        })

    # Yin variants: the Yin column names a passive counterpart of the pose on the same row.
    # Names already used by a Wikipedia row or a curated practice; a Yin name equal to one is skipped.
    taken = {norm_key(n) for p in practices + curated["practices"]
             for n in [p["name_en"], *p.get("aliases", []), *curated["wiki_extra_aliases"].get(p["slug"], [])]}
    for parent in list(practices):
        for yin_name in [y.strip() for y in parent.pop("yin").split(",") if y.strip()]:
            if norm_key(yin_name) in taken or norm_key(yin_name).rstrip("s") in {norm_key(parent["name_en"]).rstrip("s")}:
                continue                         # same name as an existing pose: not a separate practice
            taken.add(norm_key(yin_name))
            categories = sorted((set(parent["categories"]) - {"meditative"}) | {"yin"})
            practices.append({
                "slug": "yin-" + slugify(yin_name), "name_en": f"{yin_name} (Yin)", "name_sa": None, "devanagari": None,
                "type": "asana", "parent": parent["slug"], "tradition": "Yin yoga", "difficulty": 1,
                "categories": categories, "subtype": {"position": parent["subtype"]["position"], "hold_seconds": 180},
                "aliases": [yin_name], "texts": [], "source_key": "wiki_asanas",
                "description": (f"The Yin yoga counterpart of {parent['name_en']} ({parent['name_sa']}), held passively "
                                f"for several minutes. Yin versions are similar to, but not the same as, the active pose."),
            })

    for p in curated["practices"]:
        entry = dict(p)
        entry.setdefault("aliases", [])
        entry.setdefault("texts", [])
        entry["source_key"] = "ayush_cyp" if p.get("ayush") else None
        practices.append(entry)

    slugs = [p["slug"] for p in practices]
    duplicates = {s for s in slugs if slugs.count(s) > 1}
    if duplicates:
        raise SeedError(f"duplicate slugs: {sorted(duplicates)}")
    return practices


def attach_yoga_api_names(practices: list[dict]) -> tuple[int, list[str]]:
    """Match each yoga-api pose to a practice by its normalised name and add its IAST spelling as an alias."""
    by_key = {}
    for p in practices:
        for name in [p["name_sa"] or "", p["name_en"], *p["aliases"]]:
            by_key.setdefault(norm_key(name), p)
    by_api_id = {p["yoga_api_id"]: p for p in practices if p.get("yoga_api_id")}
    matched, unmatched = 0, []
    for pose in yoga_api_rows():
        target = (by_api_id.get(pose["id"]) or by_key.get(norm_key(pose["sanskrit_name_adapted"]))
                  or by_key.get(norm_key(pose["sanskrit_name"])))
        if target is None:
            unmatched.append(f'{pose["id"]} {pose["english_name"]} / {pose["sanskrit_name_adapted"]}')
            continue
        matched += 1
        target.setdefault("api_image", pose["url_png"])
        if norm_key(pose["sanskrit_name"]) == norm_key(pose["sanskrit_name_adapted"]) or target.get("yoga_api_id"):
            target["aliases"].append(pose["sanskrit_name"])
    return matched, unmatched


# Inserting ----------------------------------------------------------------------------

def insert_returning_ids(cur, sql: str, rows: list[tuple], key_index: int = 0) -> dict:
    ids = {}
    for row in rows:
        cur.execute(sql, row)
        ids[row[key_index]] = cur.fetchone()[0]
    return ids


def seed(dsn: str) -> dict:
    reference, curated, ayush, extras = (load_json(n) for n in
                                         ("reference.json", "practices.json", "ayush_cyp.json", "extras.json"))
    source_texts = parse_source_texts() + reference["source_texts_extra"]
    text_titles = {t["abbrev"]: t["title"] for t in source_texts}
    practices = build_practices(curated, text_titles)
    api_matched, api_unmatched = attach_yoga_api_names(practices)

    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY")   # fixed list, no user input

        source_id = insert_returning_ids(cur,
            "INSERT INTO source (title, author, year, url, src_type, licence) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            [(s["title"], s["author"], s["year"], s["url"], s["src_type"], s["licence"]) for s in reference["sources"]])
        source_by_key = {s["key"]: source_id[s["title"]] for s in reference["sources"]}
        text_id = insert_returning_ids(cur,
            "INSERT INTO source_text (abbrev, title, era, sort_century) VALUES (%s, %s, %s, %s) RETURNING id",
            [(t["abbrev"], t["title"], t["era"], t["sort_century"]) for t in source_texts])
        limb_by_position = insert_returning_ids(cur,
            "INSERT INTO limb (position, name_sa, name_en) VALUES (%s, %s, %s) RETURNING id",
            [(l["position"], l["name_sa"], l["name_en"]) for l in reference["limbs"]])
        tradition_id = insert_returning_ids(cur,
            "INSERT INTO tradition (name, description) VALUES (%s, %s) RETURNING id",
            [(t["name"], t["description"]) for t in reference["traditions"]])
        category_id = insert_returning_ids(cur,
            "INSERT INTO category (name, cat_group) VALUES (%s, %s) RETURNING id",
            [(c["name"], c["cat_group"]) for c in reference["categories"]])
        chakra_id = insert_returning_ids(cur,
            "INSERT INTO chakra (name_sa, position, name_en, location) VALUES (%s, %s, %s, %s) RETURNING id",
            [(c["name_sa"], c["position"], c["name_en"], c["location"]) for c in reference["chakras"]])
        condition_id = insert_returning_ids(cur,
            "INSERT INTO condition (name, cond_type, body_system, description) VALUES (%s, %s, %s, %s) RETURNING id",
            [(c["name"], c["cond_type"], c["body_system"], c["description"]) for c in reference["conditions"]])
        body_part_id = insert_returning_ids(cur, "INSERT INTO body_part (name, region, kind) VALUES (%s, %s, %s) RETURNING id",
                                            [(b["name"], b["region"], b["kind"]) for b in reference["body_parts"]])
        prop_id = insert_returning_ids(cur, "INSERT INTO prop (name) VALUES (%s) RETURNING id",
                                       [(p,) for p in reference["props"]])

        # Practices: parents before children, so parent_id can be looked up.
        practice_id = {}
        pending = list(practices)
        while pending:
            ready = [p for p in pending if not p.get("parent") or p["parent"] in practice_id]
            if not ready:
                raise SeedError(f"unknown or circular parent for: {[p['slug'] for p in pending]}")
            for p in ready:
                limb = {"asana": 3, "pranayama": 4}.get(p["type"], p.get("limb_position") if p["type"] == "meditation" else None)
                if p["type"] == "meditation" and limb is None:
                    limb = 7
                cur.execute(
                    "INSERT INTO practice (slug, name_en, name_sa, name_kn, type, parent_id, limb_id, tradition_id, "
                    "difficulty, description) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                    (p["slug"], p["name_en"], p.get("name_sa"),
                     devanagari_to_kannada(p["devanagari"]) if p.get("devanagari") else None,
                     p["type"], practice_id.get(p.get("parent")),
                     limb_by_position[limb] if limb else None,
                     need(tradition_id, p["tradition"], "tradition") if p.get("tradition") else None, p["difficulty"], p["description"]))
                practice_id[p["slug"]] = pid = cur.fetchone()[0]
                insert_subtype(cur, pid, p)
                seen = set()
                kannada = devanagari_to_kannada(p["devanagari"]) if p.get("devanagari") else None
                for alias in [p["name_en"], p.get("name_sa") or "", p.get("devanagari") or "", kannada or "", *p["aliases"]]:
                    alias = alias.strip()
                    if alias and norm_key(alias) not in seen:
                        seen.add(norm_key(alias))
                        cur.execute("INSERT INTO alias (practice_id, alias_text) VALUES (%s, %s)", (pid, alias))
                for cat in p["categories"]:
                    cur.execute("INSERT INTO practice_category (practice_id, category_id) VALUES (%s, %s)",
                                (pid, need(category_id, cat, "category")))
                for t in p["texts"]:
                    cur.execute("INSERT INTO practice_text (practice_id, source_text_id, verse_ref) VALUES (%s, %s, %s) "
                                "ON CONFLICT DO NOTHING", (pid, need(text_id, t["abbrev"], "text"), t.get("verse_ref")))
            pending = [p for p in pending if p["slug"] not in practice_id]

        def pid(slug: str) -> int:
            return need(practice_id, slug, "practice slug")

        # AYUSH: references listed on the protocol's sources page (printed p. 51).
        for slug, abbrev, verse in (("vrikshasana", "GhS", "2.36"), ("vajrasana", "GhS", "2.12"),
                                    ("bhujangasana", "GhS", "2.42"), ("shalabhasana", "GhS", "2.39"),
                                    ("shavasana", "GhS", "2.19"), ("shavasana", "HYP", "1.32"),
                                    ("baddha-konasana", "HYP", "1.53-54")):
            cur.execute("INSERT INTO practice_text (practice_id, source_text_id, verse_ref) VALUES (%s, %s, %s) "
                        "ON CONFLICT (practice_id, source_text_id) DO UPDATE SET verse_ref = EXCLUDED.verse_ref",
                        (pid(slug), text_id[abbrev], verse))

        ayush_source = source_by_key["ayush_cyp"]
        for rule in ayush["contraindications"]:
            cur.execute("INSERT INTO contraindication (practice_id, condition_id, source_id, severity, note, evidence, locator) "
                        "VALUES (%s, %s, %s, %s, %s, 'guideline', %s)",
                        (pid(rule["practice"]), need(condition_id, rule["condition"], "condition"), ayush_source,
                         rule["severity"], rule["note"], rule["locator"]))
        cat_rules = ayush["category_rules"]
        for cat_id in category_id.values():
            for cond in cat_rules["conditions"]:
                cur.execute("INSERT INTO category_contra (category_id, condition_id, source_id, severity, note, evidence, locator) "
                            "VALUES (%s, %s, %s, %s, %s, 'guideline', %s)",
                            (cat_id, need(condition_id, cond, "condition"), ayush_source, cat_rules["severity"],
                             cat_rules["note"], cat_rules["locator"]))

        benefit_id = {}
        for slug, names in ayush["benefits"].items():
            for name in names:
                if name not in benefit_id:
                    cur.execute("INSERT INTO benefit (name) VALUES (%s) RETURNING id", (name,))
                    benefit_id[name] = cur.fetchone()[0]
                cur.execute("INSERT INTO practice_benefit (practice_id, benefit_id, source_id) VALUES (%s, %s, %s)",
                            (pid(slug), benefit_id[name], ayush_source))

        for group in (ayush["body_parts"], extras["body_parts"]):
            for slug, parts in group.items():
                if slug.startswith("_"):
                    continue
                for part, action in parts.items():
                    cur.execute("INSERT INTO practice_body_part (practice_id, body_part_id, action) VALUES (%s, %s, %s) "
                                "ON CONFLICT DO NOTHING", (pid(slug), need(body_part_id, part, "body part"), action))

        for slug, steps in ayush["steps"].items():
            for number, text in enumerate(steps, start=1):
                cur.execute("INSERT INTO step (practice_id, step_no, instruction) VALUES (%s, %s, %s)",
                            (pid(slug), number, text))

        for item in ayush["props"] + extras["props"]:
            cur.execute("INSERT INTO practice_prop (practice_id, prop_id, is_required, purpose) VALUES (%s, %s, %s, %s)",
                        (pid(item["practice"]), need(prop_id, item["prop"], "prop"), item["is_required"], item["purpose"]))

        for link in ayush["preparatory_links"]:
            cur.execute("INSERT INTO practice_link (from_practice_id, to_practice_id, link_type, note) "
                        "VALUES (%s, %s, 'preparatory', %s)", (pid(link["from"]), pid(link["to"]), link["note"]))
        for link in extras["counter_poses"]:
            cur.execute("INSERT INTO practice_link (from_practice_id, to_practice_id, link_type, note) "
                        "VALUES (%s, %s, 'counter_pose', 'Common teaching convention; not from a cited source.')",
                        (pid(link["from"]), pid(link["to"])))

        for item in ayush["chakras"] + extras["chakras"]:
            cur.execute("INSERT INTO practice_chakra (practice_id, chakra_id, role) VALUES (%s, %s, %s)",
                        (pid(item["practice"]), need(chakra_id, item["chakra"], "chakra"), item["role"]))

        for seq, source_key, tradition in ((ayush["sequence"], "ayush_cyp", "AYUSH Common Yoga Protocol"),
                                           (extras["surya_namaskar"], "wiki_asanas", extras["surya_namaskar"]["tradition"])):
            cur.execute("INSERT INTO sequence (slug, name, description, tradition_id, source_id) "
                        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                        (seq["slug"], seq["name"], seq["description"], tradition_id[tradition], source_by_key[source_key]))
            seq_id = cur.fetchone()[0]
            for position, item in enumerate(seq["items"], start=1):
                cue = item[2] if len(item) > 2 else None
                cur.execute("INSERT INTO sequence_item (sequence_id, position, practice_id, hold_seconds, cue) "
                            "VALUES (%s, %s, %s, %s, %s)", (seq_id, position, pid(item[0]), item[1], cue))

        images, skipped_images = media_rows(practices, curated["media_reject"], curated["media_approved"]["files"],
                                          curated["media_approved"].get("extra", {}))
        for slug, *rest in images:
            cur.execute("INSERT INTO media (practice_id, url, alt_text, author, licence, source_url, is_primary) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s)", (pid(slug), *rest))

        conn.commit()

    return {"practices": len(practices), "yoga_api_matched": api_matched, "yoga_api_unmatched": api_unmatched,
            "images": len(images), "images_skipped": skipped_images}


YOGA_API_PAGE = "https://github.com/alexcumplido/yoga-api"


def commons_licence(short_name: str) -> str | None:
    """Commons licence name -> our media_licence value, or None when it is not one we accept."""
    name = short_name.strip()
    if name in ("CC0", "Public domain"):
        return name
    if name.startswith("CC BY-SA"):
        return "CC-BY-SA"
    if name.startswith("CC BY"):
        return "CC-BY"
    return None                                     # GPL, unknown or non-free: left out


def plain_text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment or "")).split())


def media_rows(practices: list[dict], reject: dict, approved: list[str], extra: dict) -> tuple[list[tuple], int]:
    """One row per image: (slug, url, alt, author, licence, source_url, is_primary). The illustration, when there is one, is primary."""
    raw = json.loads((RAW / "commons_media.json").read_text(encoding="utf-8"))
    by_name = {norm_key(k): v for k, v in raw["article_lead_images"].items()}
    by_name.update({norm_key(k): v for k, v in raw["list_table_files"].items()})   # the list's choice wins
    search_file = RAW / "commons_search.json"
    if search_file.exists():                       # hand-picked replacements found by fetch_media.py --search
        raw["files"].update(json.loads(search_file.read_text(encoding="utf-8"))["files"])
    rows, used, skipped = [], set(), 0
    for p in practices:
        alt = f"{p['name_en']} ({p['name_sa']})" if p.get("name_sa") else p["name_en"]
        images = []
        file = by_name.get(norm_key(p.get("name_sa") or "")) or by_name.get(norm_key(p["name_en"]))
        if p.get("name_sa") in reject:
            file = None                         # checked by eye: the picture shows something else
        checked_ok = file and file.replace("_", " ") in {name.replace("_", " ") for name in approved}
        if not checked_ok and p["slug"] in extra:
            file = extra[p["slug"]]             # a modest photo chosen by eye from the Commons search
            approved = [*approved, file]
        info = raw["files"].get(file) if file else None
        if info:
            licence = commons_licence(info["licence"])
            checked = file.replace("_", " ") in {name.replace("_", " ") for name in approved}
            if licence and checked and info["mime"] in ("image/jpeg", "image/png") and info["thumb_url"] not in used:
                author = plain_text(info["artist_html"]) or "Unknown author (see source page)"
                images.append((info["thumb_url"], alt, author[:200], licence, info["page_url"]))
            else:
                skipped += 1
        if p.get("api_image") and p["api_image"] not in used:
            images.append((p["api_image"], f"Illustration of {alt}", "Flaticon icon, via the yoga-api project",
                           "Flaticon", YOGA_API_PAGE))
        images.sort(key=lambda image: image[3] != "Flaticon")   # the clothed illustration is the main picture
        for i, (url, alt_text, author, licence, source) in enumerate(images):
            used.add(url)
            rows.append((p["slug"], url, alt_text, author, licence, source, i == 0))
    return rows, skipped


def insert_subtype(cur, practice_id: int, p: dict) -> None:
    s = p.get("subtype", {})
    kind = p["type"]
    if kind == "asana":
        cur.execute("INSERT INTO asana (practice_id, position, hold_seconds, drishti) VALUES (%s, %s, %s, %s)",
                    (practice_id, s["position"], s.get("hold_seconds"), s.get("drishti")))
    elif kind == "pranayama":
        cur.execute("INSERT INTO pranayama (practice_id, breath_ratio, rounds, uses_kumbhaka) VALUES (%s, %s, %s, %s)",
                    (practice_id, s.get("breath_ratio"), s.get("rounds"), s.get("uses_kumbhaka", False)))
    elif kind == "mudra":
        cur.execute("INSERT INTO mudra (practice_id, mudra_group) VALUES (%s, %s)", (practice_id, s["mudra_group"]))
    elif kind == "bandha":
        cur.execute("INSERT INTO bandha (practice_id, lock_region) VALUES (%s, %s)", (practice_id, s["lock_region"]))
    elif kind == "kriya":
        cur.execute("INSERT INTO kriya (practice_id, shatkarma, cleanses) VALUES (%s, %s, %s)",
                    (practice_id, s["shatkarma"], s["cleanses"]))
    elif kind == "meditation":
        cur.execute("INSERT INTO meditation (practice_id, focus, suggested_minutes) VALUES (%s, %s, %s)",
                    (practice_id, s["focus"], s.get("suggested_minutes")))
    else:
        raise SeedError(f"unknown type {kind}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    env_var = sys.argv[1] if len(sys.argv) > 1 else "PG_DSN"
    dsn = os.getenv(env_var)
    if not dsn:
        print(f"{env_var} is not set in .env")
        return 1
    try:
        summary = seed(dsn)
    except SeedError as error:
        print(f"seed stopped, nothing was loaded: {error}")
        return 1
    print(f"loaded {summary['practices']} practices")
    print(f"images loaded: {summary['images']} (left out for licence, format or not approved: {summary['images_skipped']})")
    print(f"yoga-api names matched: {summary['yoga_api_matched']} of 48")
    for line in summary["yoga_api_unmatched"]:
        print(f"  not matched (left out): {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
