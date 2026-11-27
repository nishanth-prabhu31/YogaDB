# PostgreSQL schema

Run the files in number order. All of them are safe to run again.

| File | Creates |
|---|---|
| `01_types.sql` | The 8 ENUM types |
| `02_tables.sql` | The 16 tables, with PK, FK, UNIQUE, CHECK and NOT NULL |
| `03_indexes.sql` | Indexes on foreign keys and `alias.norm_key`, plus the one-primary-image rule |
| `04_views.sql` | `v_practice_lineage`, `v_effective_contra`, `v_user_active_condition`, `v_user_practice_safety`, `v_practice_count` |
| `05_roles.sql` | The `yoga_app` least-privilege role |

## Local setup (Docker)
```
docker compose up -d
python scripts/apply_schema.py              # development database (PG_DSN)
python scripts/apply_schema.py TEST_PG_DSN  # test database
python db/mongo/setup.py                    # MongoDB collections
pytest
```

## App login user
`yoga_app` cannot log in. Create a login user that is a member of it, choosing the password yourself. Don't put it in any file except `.env`:
```sql
CREATE ROLE yoga_web LOGIN PASSWORD '<choose one>' IN ROLE yoga_app;
```
The app's `PG_DSN` then uses `yoga_web`. The schema owner (`yoga_owner`) is used only to run these files.
