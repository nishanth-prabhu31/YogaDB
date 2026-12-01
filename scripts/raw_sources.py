"""Read the two raw files in data/raw/ (never edited by hand) into plain Python rows.

wikipedia_rows(): one dict per row of the main table on Wikipedia's "List of asanas" (CC BY-SA 4.0).
yoga_api_rows(): the 48 poses from alexcumplido/yoga-api. Only names and the CC0 images are used;
                 the description text has no licence, so it is never copied (H5).
"""

import json
import re
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

# Column order of the main table on the page (revision 1377850298).
WIKI_COLUMNS = ("names", "devanagari", "english", "type", "spine", "meditation", "described", "yin", "image")


def strip_wiki_markup(text: str) -> str:
    """Wikitext cell -> plain text. Removes refs, templates, comments and link brackets."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref[^>]*/>", "", text)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    # Templates such as {{sfn|...}} can nest once; remove the inner ones first.
    for _ in range(3):
        text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[\[File:[^\]]*\]\]", "", text)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)   # [[target|label]] -> label
    text = re.sub(r"''+", "", text)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()


def split_lines(text: str) -> list[str]:
    parts = re.split(r"\n|,", text)
    return [p.strip() for p in parts if p.strip()]


def wikipedia_rows() -> list[dict]:
    data = json.loads((RAW / "wikipedia_list_of_asanas.json").read_text(encoding="utf-8"))
    wikitext = data["parse"]["wikitext"]
    start = wikitext.index('{| class= "wikitable sortable sort-under"')
    end = wikitext.index("\n|}", start)
    table = wikitext[start:end]

    rows = []
    for raw_row in table.split("\n|-")[1:]:
        # Each cell starts on a new line with "| ".
        # The text before the first "\n|" is empty, so it is dropped; empty cells are kept
        # so the columns stay aligned.
        cells = re.split(r"\n\|(?!\})", "\n" + raw_row.strip())[1:]
        if len(cells) < 8:
            continue
        values = dict(zip(WIKI_COLUMNS, cells))
        row = {
            "names": split_lines(strip_wiki_markup(re.sub(r"<br\s*/?>", "\n", values["names"]))),
            "devanagari": split_lines(strip_wiki_markup(values["devanagari"])),
            "english": split_lines(strip_wiki_markup(values["english"])),
            "type": strip_wiki_markup(values["type"]),
            "spine": strip_wiki_markup(values["spine"]),
            "meditation": strip_wiki_markup(values["meditation"]) != "",
            "described": strip_wiki_markup(values["described"]),
            "yin": strip_wiki_markup(values.get("yin", "")),
        }
        if row["names"]:
            rows.append(row)
    return rows


def yoga_api_rows() -> list[dict]:
    return json.loads((RAW / "yoga_api_poses.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    rows = wikipedia_rows()
    print(len(rows), "wikipedia rows")
    for r in rows:
        print(r)
