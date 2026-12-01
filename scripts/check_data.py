"""Check the loaded data against the business rules. Exit code 1 if any rule fails.

Usage: python scripts/check_data.py [ENV_VAR_WITH_DSN]   (default APP_PG_DSN, the read-only login)
"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
MIN_PRACTICES = 200

# (rule, SQL returning the rows that BREAK it). Every query must come back empty.
RULES = [
    ("Every practice has exactly its own subtype row (ISA total participation)",
     "SELECT slug FROM v_missing_subtype"),
    ("Every practice has at least one category (so category rules can reach it)",
     "SELECT slug FROM practice AS p WHERE NOT EXISTS "
     "(SELECT 1 FROM practice_category AS pc WHERE pc.practice_id = p.id)"),
    ("Every practice can be found by search (has at least one alias)",
     "SELECT slug FROM practice AS p WHERE NOT EXISTS (SELECT 1 FROM alias AS a WHERE a.practice_id = p.id)"),
    ("Every safety rule cites a source that has a URL",
     "SELECT c.practice_id FROM contraindication AS c JOIN source AS s ON s.id = c.source_id WHERE s.url IS NULL "
     "UNION ALL SELECT cc.category_id FROM category_contra AS cc JOIN source AS s ON s.id = cc.source_id WHERE s.url IS NULL"),
    ("Every safety rule says where in the source it is (page or section)",
     "SELECT practice_id FROM contraindication WHERE locator IS NULL "
     "UNION ALL SELECT category_id FROM category_contra WHERE locator IS NULL"),
    ("No loop in the variation tree (a practice is never its own ancestor)",
     "SELECT practice_id FROM v_practice_lineage WHERE practice_id = ancestor_id"),
    ("A variation has the same type as its parent",
     "SELECT c.slug FROM practice AS c JOIN practice AS p ON p.id = c.parent_id WHERE c.type <> p.type"),
    ("Sequence positions run 1, 2, 3 ... with no gaps",
     "SELECT sequence_id FROM sequence_item GROUP BY sequence_id HAVING MAX(position) <> COUNT(*)"),
    ("Every condition has at least one rule (otherwise it is useless in the checker)",
     "SELECT name FROM condition AS c WHERE NOT EXISTS (SELECT 1 FROM contraindication AS x WHERE x.condition_id = c.id) "
     "AND NOT EXISTS (SELECT 1 FROM category_contra AS y WHERE y.condition_id = c.id)"),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    env_var = sys.argv[1] if len(sys.argv) > 1 else "APP_PG_DSN"
    dsn = os.getenv(env_var)
    if not dsn:
        print(f"{env_var} is not set in .env")
        return 1

    failed = 0
    with psycopg.connect(dsn) as conn:
        print("Practice counts (v_practice_count):")
        for kind, base, variations, total in conn.execute("SELECT * FROM v_practice_count ORDER BY total"):
            print(f"  {kind:<11} base {base:>3}  variations {variations:>3}  total {total:>3}")
        total = conn.execute("SELECT COUNT(*) FROM practice").fetchone()[0]
        status = "ok" if total >= MIN_PRACTICES else "FAIL"
        failed += status == "FAIL"
        print(f"[{status}] at least {MIN_PRACTICES} practices (have {total})")

        kn, = conn.execute("SELECT ROUND(100.0 * COUNT(name_kn) / COUNT(*)) FROM practice").fetchone()
        print(f"[info] Kannada name filled for {kn}% of practices")
        for label, sql in (("own rules", "SELECT COUNT(*) FROM contraindication"),
                           ("category rules", "SELECT COUNT(*) FROM category_contra"),
                           ("aliases", "SELECT COUNT(*) FROM alias"),
                           ("steps", "SELECT COUNT(*) FROM step")):
            print(f"[info] {label}: {conn.execute(sql).fetchone()[0]}")

        for rule, sql in RULES:
            broken = conn.execute(sql).fetchall()
            status = "ok" if not broken else "FAIL"
            failed += status == "FAIL"
            print(f"[{status}] {rule}" + (f": {[r[0] for r in broken][:10]}" if broken else ""))

    print("all checks passed" if not failed else f"{failed} check(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
