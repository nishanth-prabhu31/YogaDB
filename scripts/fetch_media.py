"""Download image metadata (not the images) into data/raw/commons_media.json.

What it collects:
  1. The file named in the image column of each row of Wikipedia's "List of asanas".
  2. The lead image of the Wikipedia article for every practice's Sanskrit name
     (section redirects such as "Tadasana#Variations" are ignored: that image shows another pose).
  3. For every file: its licence, author and a 640 px thumbnail URL from the Wikimedia Commons API.

The images stay on Wikimedia's servers; the database stores only the URL with author and licence.
Run once, then run seed.py. Needs network access; waits between requests (Wikimedia rate limits).
"""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from raw_sources import RAW  # noqa: E402

API = "https://en.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "YogaKB-student-project/1.0 (educational database project)"
PAUSE_SECONDS = 3
BATCH = 40


def get(url: str, params: dict) -> dict:
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    request = urllib.request.Request(f"{url}?{query}", headers={"User-Agent": USER_AGENT})
    for attempt in range(6):
        time.sleep(PAUSE_SECONDS)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 5:
                raise
            time.sleep(int(error.headers.get("Retry-After") or 0) or 15 * (attempt + 1))   # rate limited: back off
    raise RuntimeError("unreachable")


def list_table_files() -> dict[str, str]:
    """First name of each table row -> file named in its image column."""
    wikitext = json.loads((RAW / "wikipedia_list_of_asanas.json").read_text(encoding="utf-8"))["parse"]["wikitext"]
    start = wikitext.index('{| class= "wikitable sortable sort-under"')
    table = wikitext[start:wikitext.index("\n|}", start)]
    files = {}
    for raw_row in table.split("\n|-")[1:]:
        cells = re.split(r"\n\|(?!\})", "\n" + raw_row.strip())[1:]
        if len(cells) < 9:
            continue
        found = re.search(r"\[\[File:([^|\]]+)", cells[8])
        name = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", cells[0]).split("<br")[0]
        name = re.sub(r"<[^>]+>|''+|\{\{[^}]*\}\}", "", name).strip()
        if found and name:
            files[name] = found.group(1).strip()
    return files


def article_lead_images(titles: list[str]) -> dict[str, str]:
    """Practice name -> lead image of its Wikipedia article (whole-article redirects only)."""
    images = {}
    for i in range(0, len(titles), BATCH):
        chunk = titles[i:i + BATCH]
        data = get(API, {"action": "query", "titles": "|".join(chunk), "prop": "pageimages",
                         "piprop": "name", "redirects": 1})["query"]
        redirect = {r["from"]: r for r in data.get("redirects", [])}
        normal = {n["from"]: n["to"] for n in data.get("normalized", [])}
        by_title = {p["title"]: p.get("pageimage") for p in data.get("pages", [])}
        for title in chunk:
            t = normal.get(title, title)
            r = redirect.get(t)
            if r and r.get("tofragment"):
                continue                       # points at a section of another pose's article
            image = by_title.get(r["to"] if r else t)
            if image:
                images[title] = image
    return images


def commons_info(files: list[str]) -> dict[str, dict]:
    info = {}
    step = 10                                   # Commons returns thumbnails for only a few files per request
    for i in range(0, len(files), step):
        chunk = files[i:i + step]
        params = {"action": "query", "titles": "|".join("File:" + f for f in chunk),
                  "prop": "imageinfo", "iiprop": "url|extmetadata|mime", "iiurlwidth": 640}
        pages, extra = [], {}
        while True:                              # the API pages large answers with "continue"
            answer = get(COMMONS, {**params, **extra})
            data = answer["query"]
            pages += [pg for pg in data.get("pages", []) if pg.get("imageinfo")]
            if "continue" not in answer:
                break
            extra = answer["continue"]
        normal = {n["to"]: n["from"] for n in data.get("normalized", [])}
        for page in pages:
            if not page.get("imageinfo"):
                continue
            ii = page["imageinfo"][0]
            meta = ii.get("extmetadata", {})
            value = lambda key: meta.get(key, {}).get("value", "")  # noqa: E731
            name = normal.get(page["title"], page["title"]).removeprefix("File:")
            info[name] = {
                "thumb_url": ii.get("thumburl") or ii.get("url"),
                "page_url": ii.get("descriptionurl"),
                "mime": ii.get("mime"),
                "licence": value("LicenseShortName"),
                "artist_html": value("Artist"),
                "credit_html": value("Credit"),
                "description_html": value("ImageDescription")[:500],
            }
    return info


def main() -> int:
    curated = json.loads((Path(__file__).resolve().parent.parent / "data" / "curated" / "practices.json")
                         .read_text(encoding="utf-8"))
    table = list_table_files()
    print(f"list table images: {len(table)}")
    names = sorted({p["name_sa"] for p in curated["practices"] if p.get("name_sa")} | set(table))
    leads = article_lead_images(names)
    print(f"article lead images: {len(leads)}")
    files = sorted(set(table.values()) | set(leads.values()))
    info = commons_info(files)
    for name in [f for f in files if f not in info]:   # the batch answer sometimes leaves a file out
        info.update(commons_info([name]))
    print(f"files with Commons metadata: {len(info)} of {len(files)}")
    out = {"retrieved": date.today().isoformat(),
           "about": "Image metadata from the Wikipedia and Wikimedia Commons APIs. Written by scripts/fetch_media.py; never edit by hand.",
           "list_table_files": table, "article_lead_images": leads, "files": info}
    (RAW / "commons_media.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def search_missing() -> int:
    """For every asana with no picture in the database, search Commons for candidate photos.
    Writes data/raw/commons_search.json. The candidates are then checked by eye; the chosen ones
    go into data/curated/practices.json (media_approved.extra)."""
    import os

    import psycopg
    from dotenv import load_dotenv
    load_dotenv(RAW.parent.parent / ".env")
    with psycopg.connect(os.environ["APP_PG_DSN"]) as conn:
        missing = conn.execute("""
            SELECT p.slug, p.name_sa, p.name_en FROM practice AS p
            WHERE p.type = 'asana' AND p.name_sa IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM v_practice_image AS i WHERE i.practice_id = p.id)
            ORDER BY p.slug""").fetchall()
    candidates = {}
    for slug, name_sa, name_en in missing:
        found = get(COMMONS, {"action": "query", "list": "search", "srnamespace": 6, "srlimit": 5,
                              "srsearch": f'"{name_sa}" filetype:bitmap'})["query"]["search"]
        candidates[slug] = [hit["title"].removeprefix("File:") for hit in found]
    files = sorted({f for fs in candidates.values() for f in fs})
    info = commons_info(files)
    for name in [f for f in files if f not in info]:
        info.update(commons_info([name]))
    print(f"asanas searched: {len(missing)}, candidate files: {len(files)}")
    out = {"retrieved": date.today().isoformat(),
           "about": "Commons search results for asanas without a picture. Written by scripts/fetch_media.py --search; never edit by hand.",
           "candidates": candidates, "files": info}
    (RAW / "commons_search.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(search_missing() if "--search" in sys.argv else main())
