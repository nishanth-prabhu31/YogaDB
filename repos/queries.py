"""All the reads the app makes. Each function takes an open connection and returns plain dicts.

Optional filters use the pattern  (%(x)s IS NULL OR column = %(x)s)  so one fixed SQL text
covers every filter combination. The only dynamic piece, the sort order, is picked from the
SORTS allow-list by key; user text never reaches the SQL string (H6).
"""

import psycopg

from repos.db import fetch_all, fetch_one

SORTS = {
    "name": "p.name_en",
    "difficulty": "p.difficulty, p.name_en",
    "oldest text first": "first_century NULLS LAST, p.name_en",
}

PRACTICE_TYPES = ("asana", "pranayama", "mudra", "bandha", "kriya", "meditation")


# Lookups for the filter controls -------------------------------------------------------

def filter_options(conn: psycopg.Connection) -> dict:
    return {
        "categories": fetch_all(conn, "SELECT id, name, cat_group::text AS cat_group FROM category ORDER BY cat_group, name"),
        "chakras": fetch_all(conn, "SELECT id, name_sa, name_en, position FROM chakra ORDER BY position"),
        "body_parts": fetch_all(conn, "SELECT id, name FROM body_part ORDER BY name"),
        "traditions": fetch_all(conn, "SELECT id, name FROM tradition ORDER BY name"),
        "conditions": fetch_all(conn, "SELECT id, name, cond_type::text AS cond_type FROM condition ORDER BY name"),
    }


def counts(conn: psycopg.Connection) -> list[dict]:
    return fetch_all(conn, "SELECT * FROM v_practice_count")


# Explore ------------------------------------------------------------------------------

def browse(conn: psycopg.Connection, *, practice_type=None, category_id=None, chakra_id=None,
           body_part_id=None, tradition_id=None, difficulty=None, base_only=False, sort="name") -> list[dict]:
    order_by = SORTS[sort] if sort in SORTS else SORTS["name"]          # allow-list, never user text
    sql = f"""
        SELECT p.id, p.slug, p.name_en, p.name_sa, p.name_kn, p.type::text AS type, p.difficulty,
               p.parent_id, parent.name_en AS parent_name, t.name AS tradition,
               (SELECT MIN(st.sort_century) FROM practice_text AS pt
                  JOIN source_text AS st ON st.id = pt.source_text_id
                 WHERE pt.practice_id = p.id) AS first_century,
               s.variation_count, img.url AS image_url
        FROM practice AS p
        LEFT JOIN practice AS parent ON parent.id = p.parent_id
        LEFT JOIN tradition AS t ON t.id = p.tradition_id
        JOIN v_practice_summary AS s ON s.practice_id = p.id
        LEFT JOIN v_practice_image AS img ON img.practice_id = p.id
        WHERE (%(type)s::practice_type IS NULL OR p.type = %(type)s::practice_type)
          AND (%(difficulty)s::smallint IS NULL OR p.difficulty = %(difficulty)s::smallint)
          AND (%(tradition)s::integer IS NULL OR p.tradition_id = %(tradition)s::integer)
          AND (NOT %(base_only)s OR p.parent_id IS NULL)
          AND (%(category)s::integer IS NULL OR EXISTS (
                SELECT 1 FROM practice_category AS pc
                WHERE pc.practice_id = p.id AND pc.category_id = %(category)s::integer))
          AND (%(chakra)s::integer IS NULL OR EXISTS (
                SELECT 1 FROM practice_chakra AS pk
                WHERE pk.practice_id = p.id AND pk.chakra_id = %(chakra)s::integer))
          AND (%(body_part)s::integer IS NULL OR EXISTS (
                SELECT 1 FROM practice_body_part AS pb
                WHERE pb.practice_id = p.id AND pb.body_part_id = %(body_part)s::integer))
        ORDER BY {order_by}
    """
    return fetch_all(conn, sql, {"type": practice_type, "difficulty": difficulty, "tradition": tradition_id,
                                 "base_only": base_only, "category": category_id, "chakra": chakra_id,
                                 "body_part": body_part_id})


# Search -------------------------------------------------------------------------------

def search(conn: psycopg.Connection, text: str, limit: int = 40) -> list[dict]:
    """Match the typed text against every alias, ignoring case, diacritics, spaces and hyphens.
    The database normalises the input with the same translate() as the norm_key column."""
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    if not escaped:
        return []
    rows = fetch_all(conn, """
        WITH q AS (
            SELECT translate(lower(%(text)s), 'āīūṛṝḷḹṅñṭḍṇśṣṃṁḥ -''', 'aiurrllnntdnssmmh') AS key
        )
        SELECT DISTINCT ON (p.id) p.id, p.slug, p.name_en, p.name_sa, p.type::text AS type,
               p.difficulty, a.alias_text AS matched,
               (SELECT img.url FROM v_practice_image AS img WHERE img.practice_id = p.id) AS image_url,
               CASE WHEN a.norm_key = q.key THEN 0
                    WHEN a.norm_key LIKE q.key || '%%' THEN 1
                    ELSE 2 END AS rank
        FROM alias AS a
        CROSS JOIN q
        JOIN practice AS p ON p.id = a.practice_id
        WHERE q.key <> '' AND a.norm_key LIKE '%%' || q.key || '%%'
        ORDER BY p.id, rank, length(a.alias_text)
    """, {"text": escaped})
    # Best matches first: exact, then starts-with, then contains.
    return sorted(rows, key=lambda r: (r["rank"], r["name_en"]))[:limit]


# Practice detail ----------------------------------------------------------------------

def practice_by_slug(conn: psycopg.Connection, slug: str) -> dict | None:
    return fetch_one(conn, """
        SELECT p.*, p.type::text AS type, t.name AS tradition, l.name_sa AS limb_sa, l.name_en AS limb_en,
               l.position AS limb_position, parent.slug AS parent_slug, parent.name_en AS parent_name,
               a.position::text AS position, a.hold_seconds, a.drishti,
               pr.breath_ratio, pr.rounds, pr.uses_kumbhaka,
               m.mudra_group, b.lock_region, k.shatkarma, k.cleanses,
               me.focus, me.suggested_minutes, s.variation_count, s.alias_count
        FROM practice AS p
        LEFT JOIN tradition AS t ON t.id = p.tradition_id
        LEFT JOIN limb AS l ON l.id = p.limb_id
        LEFT JOIN practice AS parent ON parent.id = p.parent_id
        LEFT JOIN asana AS a ON a.practice_id = p.id
        LEFT JOIN pranayama AS pr ON pr.practice_id = p.id
        LEFT JOIN mudra AS m ON m.practice_id = p.id
        LEFT JOIN bandha AS b ON b.practice_id = p.id
        LEFT JOIN kriya AS k ON k.practice_id = p.id
        LEFT JOIN meditation AS me ON me.practice_id = p.id
        JOIN v_practice_summary AS s ON s.practice_id = p.id
        WHERE p.slug = %s
    """, (slug,))


def practice_details(conn: psycopg.Connection, practice_id: int) -> dict:
    """Everything shown on the detail page apart from the practice row itself."""
    pid = (practice_id,)
    return {
        "aliases": fetch_all(conn, "SELECT alias_text FROM alias WHERE practice_id = %s ORDER BY alias_text", pid),
        "steps": fetch_all(conn, "SELECT step_no, instruction FROM step WHERE practice_id = %s ORDER BY step_no", pid),
        "categories": fetch_all(conn, """
            SELECT c.name, c.cat_group::text AS cat_group FROM practice_category AS pc
            JOIN category AS c ON c.id = pc.category_id WHERE pc.practice_id = %s ORDER BY c.cat_group, c.name""", pid),
        "body_parts": fetch_all(conn, """
            SELECT b.name, pb.action::text AS action FROM practice_body_part AS pb
            JOIN body_part AS b ON b.id = pb.body_part_id WHERE pb.practice_id = %s ORDER BY b.name""", pid),
        "chakras": fetch_all(conn, """
            SELECT c.name_sa, c.name_en, pk.role::text AS role FROM practice_chakra AS pk
            JOIN chakra AS c ON c.id = pk.chakra_id WHERE pk.practice_id = %s ORDER BY c.position""", pid),
        "benefits": fetch_all(conn, """
            SELECT b.name, s.title AS source FROM practice_benefit AS pb
            JOIN benefit AS b ON b.id = pb.benefit_id JOIN source AS s ON s.id = pb.source_id
            WHERE pb.practice_id = %s ORDER BY b.name""", pid),
        "props": fetch_all(conn, """
            SELECT pr.name, pp.is_required, pp.purpose FROM practice_prop AS pp
            JOIN prop AS pr ON pr.id = pp.prop_id WHERE pp.practice_id = %s ORDER BY pr.name""", pid),
        "texts": fetch_all(conn, """
            SELECT st.abbrev, st.title, st.era, pt.verse_ref FROM practice_text AS pt
            JOIN source_text AS st ON st.id = pt.source_text_id
            WHERE pt.practice_id = %s ORDER BY st.sort_century""", pid),
        "links": fetch_all(conn, """
            SELECT 'out' AS direction, pl.link_type::text AS link_type, p.slug, p.name_en, pl.note
            FROM practice_link AS pl JOIN practice AS p ON p.id = pl.to_practice_id
            WHERE pl.from_practice_id = %s
            UNION ALL
            SELECT 'in', pl.link_type::text, p.slug, p.name_en, pl.note
            FROM practice_link AS pl JOIN practice AS p ON p.id = pl.from_practice_id
            WHERE pl.to_practice_id = %s
            ORDER BY 2, 1, 4""", (practice_id, practice_id)),
        "rules": fetch_all(conn, """
            SELECT c.name AS condition, ci.severity::text AS severity, ci.note, ci.locator,
                   s.title AS source, s.url
            FROM contraindication AS ci
            JOIN condition AS c ON c.id = ci.condition_id JOIN source AS s ON s.id = ci.source_id
            WHERE ci.practice_id = %s ORDER BY ci.severity DESC, c.name""", pid),
        "inherited": fetch_all(conn, """
            SELECT c.name AS condition, ec.severity::text AS severity, ec.note, ec.locator, ec.rule_level,
                   fp.name_en AS from_practice, cat.name AS from_category
            FROM v_effective_contra AS ec
            JOIN condition AS c ON c.id = ec.condition_id
            LEFT JOIN practice AS fp ON fp.id = ec.from_practice_id
            LEFT JOIN category AS cat ON cat.id = ec.from_category_id
            WHERE ec.practice_id = %s AND ec.rule_level <> 'own'
            ORDER BY ec.severity DESC, c.name""", pid),
        "sequences": fetch_all(conn, """
            SELECT DISTINCT s.slug, s.name FROM sequence_item AS si
            JOIN sequence AS s ON s.id = si.sequence_id WHERE si.practice_id = %s ORDER BY s.name""", pid),
        "media": fetch_all(conn, """
            SELECT url, alt_text, author, licence::text AS licence, source_url FROM media
            WHERE practice_id = %s ORDER BY is_primary DESC""", pid),
        "image": fetch_one(conn, "SELECT * FROM v_practice_image WHERE practice_id = %s", pid),
    }


def variation_tree(conn: psycopg.Connection, practice_id: int) -> list[dict]:
    """The whole family the practice belongs to: walk UP to the root, then DOWN through every
    descendant (two recursive CTEs). depth 0 is the root."""
    return fetch_all(conn, """
        WITH RECURSIVE up (id, parent_id) AS (
            SELECT id, parent_id FROM practice WHERE id = %(id)s
            UNION ALL
            SELECT p.id, p.parent_id FROM practice AS p JOIN up ON p.id = up.parent_id
        ),
        root AS (SELECT id FROM up WHERE parent_id IS NULL),
        down (id, depth, path) AS (
            SELECT p.id, 0, ARRAY[p.name_en] FROM practice AS p JOIN root ON root.id = p.id
            UNION ALL
            SELECT c.id, d.depth + 1, d.path || c.name_en
            FROM practice AS c JOIN down AS d ON c.parent_id = d.id
            WHERE d.depth < 10
        )
        SELECT p.id, p.slug, p.name_en, p.name_sa, d.depth
        FROM down AS d JOIN practice AS p ON p.id = d.id
        ORDER BY d.path
    """, {"id": practice_id})


def neighbours(conn: psycopg.Connection, practice_id: int) -> dict:
    """Previous and next practice in alphabetical order (wrapping round), for the arrows on the page."""
    return fetch_one(conn, """
        WITH ordered AS (
            SELECT id, slug, name_en,
                   LAG(slug)  OVER (ORDER BY name_en, id) AS prev_slug,
                   LEAD(slug) OVER (ORDER BY name_en, id) AS next_slug
            FROM practice
        )
        SELECT COALESCE(prev_slug, (SELECT slug FROM practice ORDER BY name_en DESC, id DESC LIMIT 1)) AS prev_slug,
               COALESCE(next_slug, (SELECT slug FROM practice ORDER BY name_en, id LIMIT 1)) AS next_slug
        FROM ordered WHERE id = %s""", (practice_id,))


def random_slug(conn: psycopg.Connection, with_image: bool = True) -> str:
    return fetch_one(conn, """
        SELECT p.slug FROM practice AS p
        WHERE NOT %s OR EXISTS (SELECT 1 FROM media AS m WHERE m.practice_id = p.id)
        ORDER BY random() LIMIT 1""", (with_image,))["slug"]


def featured(conn: psycopg.Connection, day_number: int) -> dict:
    """Practice of the day: the same one all day, a different one each day. Only the illustrations are
    used here, so the front page always shows a consistent, fully clothed drawing."""
    return fetch_one(conn, """
        SELECT p.slug, p.name_en, p.name_sa, p.type::text AS type, p.description, img.url AS image_url,
               img.author, img.licence
        FROM practice AS p
        JOIN v_practice_image AS img ON img.practice_id = p.id AND NOT img.inherited AND img.licence = 'Flaticon'
        ORDER BY p.id
        OFFSET %s LIMIT 1""", (day_number,))


def featured_count(conn: psycopg.Connection) -> int:
    return fetch_one(conn, "SELECT COUNT(*) AS n FROM v_practice_image WHERE NOT inherited AND licence = 'Flaticon'")["n"]


# Sequences ----------------------------------------------------------------------------

def sequences(conn: psycopg.Connection) -> list[dict]:
    return fetch_all(conn, """
        SELECT s.id, s.slug, s.name, s.description, v.item_count, v.total_seconds,
               t.name AS tradition, src.title AS source, src.url AS source_url
        FROM sequence AS s
        JOIN v_sequence_summary AS v ON v.sequence_id = s.id
        LEFT JOIN tradition AS t ON t.id = s.tradition_id
        JOIN source AS src ON src.id = s.source_id
        ORDER BY s.name""")


def sequence_items(conn: psycopg.Connection, sequence_id: int) -> list[dict]:
    return fetch_all(conn, """
        SELECT si.position, si.hold_seconds, si.cue, p.slug, p.name_en, p.name_sa, p.type::text AS type
        FROM sequence_item AS si JOIN practice AS p ON p.id = si.practice_id
        WHERE si.sequence_id = %s ORDER BY si.position""", (sequence_id,))


# Condition checker --------------------------------------------------------------------

def condition_check(conn: psycopg.Connection, condition_ids: list[int]) -> list[dict]:
    """One row per practice with its label for the chosen conditions (SQL function condition_check)."""
    return fetch_all(conn, """
        SELECT p.slug, p.name_en, p.name_sa, p.type::text AS type, cc.label,
               c.name AS condition, cc.note, cc.locator, cc.rule_level,
               s.title AS source, fp.name_en AS from_practice, cat.name AS from_category
        FROM condition_check(%s::integer[]) AS cc
        JOIN practice AS p ON p.id = cc.practice_id
        LEFT JOIN condition AS c ON c.id = cc.condition_id
        LEFT JOIN source AS s ON s.id = cc.source_id
        LEFT JOIN practice AS fp ON fp.id = cc.from_practice_id
        LEFT JOIN category AS cat ON cat.id = cc.from_category_id
        ORDER BY CASE cc.label WHEN 'avoid' THEN 0 WHEN 'modify' THEN 1 WHEN 'caution' THEN 2 ELSE 3 END,
                 p.name_en""", (condition_ids,))
