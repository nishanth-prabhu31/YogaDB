"""Step 4 checks: constraints reject bad data, and the views apply the rules.
Every test runs inside a transaction that is rolled back, so the test database stays empty."""

import psycopg
import pytest
from psycopg import errors


def one(db, sql, params=()):
    return db.execute(sql, params).fetchone()[0]


def add_practice(db, slug, parent_id=None):
    return one(db,
               "INSERT INTO practice (slug, name_en, type, parent_id, difficulty, description) "
               "VALUES (%s, %s, 'asana', %s, 2, 'test') RETURNING id",
               (slug, slug, parent_id))


def add_source(db):
    return one(db, "INSERT INTO source (title, src_type) VALUES ('Test source', 'journal') RETURNING id")


def add_condition(db, name="test condition"):
    return one(db, "INSERT INTO condition (name, cond_type) VALUES (%s, 'chronic') RETURNING id", (name,))


def add_category(db, name="test category"):
    return one(db, "INSERT INTO category (name, cat_group) VALUES (%s, 'position') RETURNING id", (name,))


def add_user(db):
    return one(db, "INSERT INTO app_user (name) VALUES ('Test user') RETURNING id")


def expect_error(db, error, sql, params=()):
    with pytest.raises(error):
        with db.transaction():
            db.execute(sql, params)


# Constraints --------------------------------------------------------------

def test_duplicate_favourite_is_rejected(db):
    user, practice = add_user(db), add_practice(db, "t-fav")
    db.execute("INSERT INTO favourite (user_id, practice_id) VALUES (%s, %s)", (user, practice))
    expect_error(db, errors.UniqueViolation,
                 "INSERT INTO favourite (user_id, practice_id) VALUES (%s, %s)", (user, practice))


def test_contra_without_source_is_rejected(db):
    practice, condition = add_practice(db, "t-contra"), add_condition(db)
    expect_error(db, errors.NotNullViolation,
                 "INSERT INTO contra (practice_id, condition_id, severity, note, evidence) "
                 "VALUES (%s, %s, 'avoid', 'n', 'study')", (practice, condition))


def test_difficulty_4_is_rejected(db):
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO practice (slug, name_en, type, difficulty, description) "
                 "VALUES ('t-hard', 'x', 'asana', 4, 'x')")


def test_practice_cannot_be_its_own_parent(db):
    practice = add_practice(db, "t-self")
    expect_error(db, errors.CheckViolation, "UPDATE practice SET parent_id = id WHERE id = %s", (practice,))


def test_second_primary_image_is_rejected(db):
    practice = add_practice(db, "t-media")
    insert = ("INSERT INTO media (practice_id, url, alt_text, author, licence, source_url, is_primary) "
              "VALUES (%s, %s, 'alt', 'author', 'CC0', 'page', true)")
    db.execute(insert, (practice, "https://example.org/a.png"))
    expect_error(db, errors.UniqueViolation, insert, (practice, "https://example.org/b.png"))


def test_unlisted_image_licence_is_rejected(db):
    practice = add_practice(db, "t-licence")
    expect_error(db, errors.InvalidTextRepresentation,
                 "INSERT INTO media (practice_id, url, alt_text, author, licence, source_url) "
                 "VALUES (%s, 'https://example.org/c.png', 'alt', 'author', 'All rights reserved', 'page')",
                 (practice,))


def test_end_date_before_start_date_is_rejected(db):
    user, condition = add_user(db), add_condition(db)
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO user_condition (user_id, condition_id, start_date, end_date) "
                 "VALUES (%s, %s, '2026-05-01', '2026-04-01')", (user, condition))


def test_practice_cannot_be_deleted_while_referenced(db):
    parent = add_practice(db, "t-parent")
    add_practice(db, "t-child", parent)
    expect_error(db, errors.ForeignKeyViolation, "DELETE FROM practice WHERE id = %s", (parent,))


def test_norm_key_strips_diacritics_and_spaces(db):
    practice = add_practice(db, "t-alias")
    key = one(db, "INSERT INTO alias (practice_id, alias_text) VALUES (%s, %s) RETURNING norm_key",
              (practice, "Vṛkṣ-āsana Pose"))
    assert key == "vrksasanapose"


# Views ----------------------------------------------------------------------

def test_own_rule_wins_and_inherited_rule_takes_the_worst(db):
    """ADR-012: the parent keeps its own 'caution'; the untagged child gets the parent's
    category 'avoid', because it is worse than the parent's own 'caution'."""
    source, condition, category = add_source(db), add_condition(db), add_category(db)
    parent = add_practice(db, "t-p")
    child = add_practice(db, "t-c", parent)
    db.execute("INSERT INTO practice_category VALUES (%s, %s)", (parent, category))
    db.execute("INSERT INTO contra VALUES (%s, %s, 'caution', 'own', 'study', %s)", (parent, condition, source))
    db.execute("INSERT INTO category_contra VALUES (%s, %s, 'avoid', 'cat', 'study', %s)", (category, condition, source))

    rows = dict(db.execute(
        "SELECT practice_id, severity::text || '/' || rule_level FROM v_effective_contra "
        "WHERE condition_id = %s", (condition,)).fetchall())
    assert rows == {parent: "caution/own", child: "avoid/category"}


def test_label_ignores_ended_conditions_and_says_no_known_rule(db):
    source, user = add_source(db), add_user(db)
    practice = add_practice(db, "t-label")
    ended = add_condition(db, "ended condition")
    db.execute("INSERT INTO contra VALUES (%s, %s, 'avoid', 'n', 'study', %s)", (practice, ended, source))
    db.execute("INSERT INTO user_condition VALUES (%s, %s, '2020-01-01', '2020-02-01')", (user, ended))

    label = one(db, "SELECT label FROM v_user_practice_safety WHERE user_id = %s AND practice_id = %s",
                (user, practice))
    assert label == "no known rule"


def test_practice_count_has_a_total_row(db):
    parent = add_practice(db, "t-count")
    add_practice(db, "t-count-var", parent)
    total = db.execute("SELECT base_count, variation_count, total FROM v_practice_count "
                       "WHERE practice_type = 'TOTAL'").fetchone()
    assert total == (1, 1, 2)


# Least-privilege role ------------------------------------------------------------

def test_app_role_cannot_delete_practices_or_change_the_schema(db):
    practice = add_practice(db, "t-role")
    db.execute("SET LOCAL ROLE yoga_app")
    expect_error(db, errors.InsufficientPrivilege, "DELETE FROM practice WHERE id = %s", (practice,))
    expect_error(db, errors.InsufficientPrivilege, "DROP TABLE favourite")
    expect_error(db, errors.InsufficientPrivilege, "CREATE TABLE sneaky (id int)")
