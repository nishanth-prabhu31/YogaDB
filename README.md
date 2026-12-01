# Yoga KB 🧘
**A yoga-centric, safety-aware knowledge base.** 236 practices (asanas and their variations, pranayama, mudra, bandha, kriya, meditation) with names in English, Sanskrit and Kannada. Pick your health conditions and every practice is labelled *avoid*, *modify*, *caution* or *no known rule*, with the reason and the source page for every rule.

DBMS Experiential Learning project · PostgreSQL + Python (Streamlit)

---

## Why
Yoga apps list poses, but none of the free ones can answer *"I have high blood pressure and a bad knee, what should I avoid?"* with structured, sourced data. That's the gap we fill.

## Stack
| Part | Tech | Holds |
|---|---|---|
| Database | PostgreSQL 18 (local) | Practices and their subtypes, names, steps, sequences, categories, body parts, chakras, benefits, texts, conditions, contraindications, sources |
| App | Python + Streamlit | Explore, search, practice detail, sequences, condition checker |

## Status
🟡 **Database and app built; documents next.** The schema, seed data (236 practices, 138 credited images), app and tests (44 passing) work locally. The ER and DFD diagrams, report and viva sheet come next. Live progress is in [AGENTS.md → Status Board](AGENTS.md#5-status-board).

## Docs: start here
| File | What's inside |
|---|---|
| [docs/SCHEMA.md](docs/SCHEMA.md) | **The current schema**: every table, where each ER component lives, views, roles |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Decisions (ADRs), including the 2026-12-01 redesign (ADR-015 to ADR-018) |
| [docs/PRD.md](docs/PRD.md) | What we set out to build, and the rubric mapping |
| [docs/RESEARCH.md](docs/RESEARCH.md) | Datasets, licences, evidence |
| [AGENTS.md](AGENTS.md) | Build manual, plus the live status, change log and open questions |

## Run it (Windows, native PostgreSQL)
You need Python 3.11+ and PostgreSQL running on localhost:5432. Put the `postgres` superuser password in `.env` as `PG_SUPERUSER_PASSWORD` (copy `.env.example` first).
```
pip install -r requirements.txt
python scripts/setup_local_db.py            # roles, databases, passwords into .env (once)
python scripts/apply_schema.py              # build the schema in yoga_kb
python scripts/seed.py                      # load the data (safe to re-run)
python scripts/check_data.py                # business-rule checks
pytest                                      # 42 tests on the separate yoga_test database
streamlit run app/app.py                    # open http://localhost:8501
```
`python scripts/apply_schema.py PG_DSN --reset` drops and rebuilds the development schema.

## Where the data comes from
- **Safety rules, benefits, steps, the CYP sequence:** Ministry of Ayush, *Common Yoga Protocol* (2022), cited by page. Rewritten in our own words.
- **Pose names, types, earliest texts:** Wikipedia, *List of asanas*, revision 1377850298 (CC BY-SA 4.0).
- **Alternative spellings:** the yoga-api project (names only).
- Everything else (pranayama, mudra, bandha, kriya, meditation, variations) is in `data/curated/*.json`, written by the team. Tags that are teaching convention rather than a cited fact are marked as such.

## Team
- Nishanth
- `<teammate>`

## Disclaimer
This is an educational database project, **not medical advice**. *No known rule* means this database has no rule, not that a practice is safe. Talk to a qualified professional before starting any yoga practice if you have a health condition.
