# Raw data sources

Files in this folder are stored exactly as downloaded and are never edited by hand. Cleaning happens in scripts (Step 6).

| File | Source | Retrieved | Licence | SHA-256 |
|---|---|---|---|---|
| `wikipedia_list_of_asanas.json` | Wikipedia API, page "List of asanas", revision 1377850298: https://en.wikipedia.org/w/api.php?action=parse&page=List_of_asanas&prop=wikitext%7Crevid&format=json&formatversion=2 | 2026-11-09 | CC BY-SA 4.0, attribution required | `ae82ff928b2cbb842632120e510421325ec8ba943e6747e8f0724d67ae8fc5fb` |
| `yoga_api_poses.json` | alexcumplido/yoga-api: https://yoga-api-nzy4.onrender.com/v1/poses | 2026-11-09 | Code and API structure: MIT. Images vary by style (below). Text: no licence stated. | `b3815a2ddf2e7bda3d265e5da73478864e2e0301d7b90641e0724d0c66cf8cf0` |
| `ayush_cyp_2022.pdf` (git-ignored, 26 MB) | Ministry of AYUSH Common Yoga Protocol: https://www.sanskrit.nic.in/uploads/CYP_2022/English.pdf | 2026-11-09 | Government publication. Use facts only, in our own words. | `c1396518267ce0f602d6fb54d3445f8b7d353a6485ce8303295b5f4825cfb6eb` |

## Rules for using these files

- **yoga-api text:** the licence covers the code and API structure, and doesn't mention `pose_description` or `pose_benefits`. Use them only to cross-check facts, and write our own descriptions (H5).
- **yoga-api images:** red images are CC0. Pink and green images come from Flaticon and need the attribution given in that project's README. Pink and green are outside our allowed licence list (CC0, CC BY, CC BY-SA), so use red only.
- **Wikipedia:** keep the attribution and the revision number above in the report's references.
- **AYUSH PDF:** to get it again, download it from the URL above into this folder and compare the SHA-256.

## Coverage so far (2026-11-09)

| Measure | Count |
|---|---|
| Wikipedia main table rows | 91 |
| yoga-api poses | 48 |
| Base poses across both (upper limit) | about 118 |

The 118 is an upper limit because it only merges exact spelling matches, so some of the same poses under different spellings are still counted twice. Step 6 merges them properly using `norm_key`.

## Update 2026-12-01

- `ayush_cyp_2022.pdf` downloaded again from the URL above; its SHA-256 matches the table. Its body text is drawn as outlines, so text extraction returns only headings. The Caution, Benefits and Technique boxes were read from the rendered pages and entered by hand into `data/curated/ayush_cyp.json`, with the printed page number for each fact (PDF page = printed page + 14).
- **yoga-api images are NOT used.** The `url_png` and `url_svg` files are the green illustrated style, which this project's earlier review placed under the Flaticon attribution terms (outside CC0 / CC BY / CC BY-SA). No image from this dataset is loaded; only pose names are used to add alternative spellings. 46 of 48 poses matched a practice; the two that did not (Crescent Moon / Ashta Chandrasana, Pigeon / Supta Kapotasana) were left out because their names conflict with other poses.
- The Wikipedia table's image column is not used either: each Commons file has its own licence, which has not been checked (AGENTS.md OQ8).

## Update 2026-12-01 (images)

- `commons_media.json` is written by `scripts/fetch_media.py` from the Wikipedia and Wikimedia Commons APIs: the file in the list table's image column, each article's lead image, and for each file its licence, author and a thumbnail URL. Only the metadata is stored; the images stay on Wikimedia's servers.
- Accepted: CC0, Public domain, CC BY, CC BY-SA. Left out: GPL and anything else. Pictures that show a different pose or subject are listed in `data/curated/practices.json` under `media_reject`.
- The team decided to use the yoga-api `url_png` illustrations under Flaticon's free licence, credited as "Flaticon icon, via the yoga-api project" with a link to the project (AGENTS.md H5, OQ8). This replaces the earlier note above that no yoga-api image is used.
