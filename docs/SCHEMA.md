# Current Schema: Yoga-centric Model

| | |
|---|---|
| **Last updated** | 2026-12-01 |
| **Status** | Built, seeded and tested (31 tables, 7 views/functions) |
| **Built by** | `db/postgres/01_types.sql` to `05_roles.sql` |
| **Decisions** | [ARCHITECTURE.md](ARCHITECTURE.md) ADR-012, ADR-013, ADR-015 to ADR-018 |

This file replaces data-spec.md and normalization.md as the description of the live schema. Use it to draw the ER diagram and the DFD.

---

## 1. Where each ER component lives

| ER component | In this schema | How it is enforced |
|---|---|---|
| **Strong entities** | `practice`, `condition`, `source`, `source_text`, `limb`, `tradition`, `category`, `body_part`, `benefit`, `chakra`, `prop`, `sequence`, `media` | Surrogate `id` primary key |
| **ISA specialization** (disjoint, total) | PRACTICE → `asana`, `pranayama`, `mudra`, `bandha`, `kriya`, `meditation` | Each subtype table has `practice_id` as its key and a `type` column pinned by CHECK. The foreign key `(practice_id, type) → practice(id, type)` makes it **disjoint**: an asana row can only point at a practice of type asana. **Total** participation is checked by the view `v_missing_subtype` (must be empty) |
| **Weak entity** STEP | `step (practice_id, step_no)` | Partial key `step_no`; owner is PRACTICE |
| **Weak entity** SEQUENCE_ITEM | `sequence_item (sequence_id, position)` | Partial key `position`; owner is SEQUENCE |
| **Recursive 1:N** *variation of* | `practice.parent_id → practice.id` | CHECK `parent_id <> id`; the recursive views stop at depth 10 |
| **Recursive M:N** *counter-pose of*, *preparatory for* | `practice_link (from, to, link_type)` | CHECK `from <> to` |
| **Composite attribute** name | `name_en`, `name_sa`, `name_kn` | Kannada is converted from Devanagari by script, never typed |
| **Multivalued attribute** alias | `alias (practice_id, alias_text)` | `norm_key` is a GENERATED column; UNIQUE per practice |
| **Derived attributes** | variation count, alias count (`v_practice_summary`); sequence item count and total time (`v_sequence_summary`) | Computed in views, never stored |
| **M:N with attributes** | `practice_body_part.action`, `practice_chakra.role`, `practice_benefit.source_id`, `practice_prop.is_required / purpose`, `practice_text.verse_ref` | Composite primary keys |
| **M:N without attributes** | `practice_category` | Composite primary key |
| **Ternary relationship** CONTRAINDICATION | `contraindication (practice_id, condition_id, source_id)` + severity, note, evidence, locator | All three keys NOT NULL and part of the primary key: no rule without a source |
| **Category-level rule** | `category_contra (category_id, condition_id, source_id)` | Same shape as the ternary |
| **1:N** | practice → limb, practice → tradition, sequence → tradition, sequence → source, media → practice | Foreign keys, `ON DELETE RESTRICT` |

## 2. Tables (31)

| Group | Table | Key | Main columns |
|---|---|---|---|
| Lookup | `source` | id | title, author, year, url, src_type, licence |
| | `source_text` | id | abbrev (UNIQUE), title, era, sort_century |
| | `limb` | id | position 1-8 (UNIQUE), name_sa, name_en |
| | `tradition` | id | name (UNIQUE), description |
| | `category` | id | name (UNIQUE), cat_group |
| | `body_part` | id | name (UNIQUE), region (upper body / core / lower body), kind (joint / muscle group / spinal region / body area) |
| | `benefit`, `prop` | id | name (UNIQUE) |
| | `chakra` | id | position 1-7 (UNIQUE), name_sa, name_en, location |
| | `condition` | id | name (UNIQUE), cond_type, body_system, description |
| Supertype | `practice` | id | slug (UNIQUE), name_en, name_sa, name_kn, type, parent_id, limb_id, tradition_id, difficulty 1-3, description; UNIQUE (id, type) |
| Subtypes | `asana` | practice_id | position, hold_seconds, drishti |
| | `pranayama` | practice_id | breath_ratio (e.g. 1:2), rounds, uses_kumbhaka |
| | `mudra` | practice_id | mudra_group (hasta, mana, kaya, bandha, adhara) |
| | `bandha` | practice_id | lock_region |
| | `kriya` | practice_id | shatkarma (one of the six), cleanses |
| | `meditation` | practice_id | focus, suggested_minutes |
| Multivalued | `alias` | id | practice_id, alias_text, norm_key (generated) |
| Weak | `step` | (practice_id, step_no) | instruction |
| | `sequence_item` | (sequence_id, position) | practice_id, hold_seconds, cue |
| Entity | `sequence` | id | slug, name, description, tradition_id, source_id |
| Recursive | `practice_link` | (from, to, link_type) | note |
| M:N | `practice_category`, `practice_body_part`, `practice_chakra`, `practice_benefit`, `practice_prop`, `practice_text` | composite | see §1 |
| Safety | `contraindication`, `category_contra` | ternary composite | severity, note, evidence, locator |
| Media | `media` | id | url (UNIQUE), alt_text, author, licence, source_url, is_primary (one per practice, partial unique index) |

## 3. Views and the function

| Object | What it does | DBMS concept |
|---|---|---|
| `v_practice_lineage` | every (practice, ancestor, depth) | recursive CTE |
| `v_effective_contra` | one effective rule per (practice, condition) by ADR-012, with `rule_level` own / ancestor / category | CTEs, `DISTINCT ON`, `NOT EXISTS`, ENUM ordering |
| `condition_check(int[])` | one label per practice for the chosen conditions; `no known rule` when none (ADR-013) | SQL function, `= ANY(array)`, `LEFT JOIN` |
| `v_practice_count` | counts by type with a TOTAL row | `GROUP BY ROLLUP`, `FILTER` |
| `v_practice_summary` | derived attributes of practice | correlated subqueries |
| `v_sequence_summary` | derived attributes of sequence | `LEFT JOIN` + `SUM` |
| `v_missing_subtype` | total-participation check of the ISA | `NOT EXISTS` |
| `v_practice_image` | one picture per practice: its own, or its nearest ancestor's | `UNION ALL` + recursive view, `DISTINCT ON` |

## 4. Normal form

Every table is in 3NF: each non-key column depends on the whole key and nothing but the key. Notes for the viva:
- `practice.name_kn` depends on the key (it is derived from the Devanagari name by the seed script, not from another column of the table).
- `alias.norm_key` is functionally determined by `alias_text`, a non-key column, which is a transitive dependency. It is kept on purpose as a GENERATED column for indexed search: the database computes it, so it can never disagree. This is the one documented exception, as before.
- The subtype tables repeat `type`, which is constant per table. It exists only to make the disjoint ISA enforceable by a foreign key; a CHECK pins it.

## 5. Roles

| Role | Can log in | Rights |
|---|---|---|
| `yoga_owner` | yes | owns `yoga_kb` and `yoga_test`; runs the schema and seed scripts |
| `yoga_app` | no | SELECT on every table and view, EXECUTE on `condition_check` |
| `yoga_web` | yes | member of `yoga_app`; the Streamlit app's login |

## 6. Data in it (2026-12-01)

Loaded by `scripts/seed.py`, checked by `scripts/check_data.py`.

| Type | Base | Variations | Total |
|---|---|---|---|
| asana | 105 | 49 | 154 |
| mudra | 41 | 2 | 43 |
| kriya | 6 | 14 | 20 |
| pranayama | 10 | 0 | 10 |
| meditation | 5 | 0 | 5 |
| bandha | 4 | 0 | 4 |
| **Total** | **171** | **65** | **236** |

71 practice-level rules and 36 category-level rules (18 categories × pregnancy and menstruation), all from the AYUSH Common Yoga Protocol with a page number; 29 conditions; 2 sequences; 122 steps.

`media` holds 138 images (licence one of CC0, Public domain, CC-BY, CC-BY-SA, Flaticon); 150 practices show a picture through `v_practice_image`.
