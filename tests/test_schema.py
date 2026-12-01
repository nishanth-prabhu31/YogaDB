"""Constraint tests: the database itself must reject bad data.
Every test runs inside a transaction that is rolled back, so the test database stays empty."""

import pytest
from psycopg import errors

from conftest import add_category, add_condition, add_practice, add_source, one


def expect_error(db, error, sql, params=()):
    with pytest.raises(error):
        with db.transaction():
            db.execute(sql, params)


# Core table ---------------------------------------------------------------------------

def test_difficulty_4_is_rejected(db):
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO practice (slug, name_en, type, difficulty, description) VALUES ('t-hard', 'x', 'asana', 4, 'x')")


def test_bad_slug_is_rejected(db):
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO practice (slug, name_en, type, difficulty, description) VALUES ('Bad Slug', 'x', 'asana', 1, 'x')")


def test_practice_cannot_be_its_own_parent(db):
    practice = add_practice(db, "t-self")
    expect_error(db, errors.CheckViolation, "UPDATE practice SET parent_id = id WHERE id = %s", (practice,))


def test_practice_with_dependants_cannot_be_deleted(db):
    parent = add_practice(db, "t-parent")
    add_practice(db, "t-child", parent_id=parent)
    # ON DELETE RESTRICT reports its own error class, RestrictViolation.
    expect_error(db, errors.RestrictViolation, "DELETE FROM practice WHERE id = %s", (parent,))


# ISA: disjoint subtypes -----------------------------------------------------------------

def test_subtype_row_must_match_the_practice_type(db):
    mudra = add_practice(db, "t-mudra", kind="mudra")
    # An ASANA row pointing at a mudra breaks the composite foreign key (practice_id, type).
    expect_error(db, errors.ForeignKeyViolation,
                 "INSERT INTO asana (practice_id, position) VALUES (%s, 'standing')", (mudra,))


def test_subtype_type_column_cannot_be_changed(db):
    asana = add_practice(db, "t-asana")
    expect_error(db, errors.CheckViolation, "UPDATE asana SET type = 'mudra' WHERE practice_id = %s", (asana,))


def test_missing_subtype_is_reported(db):
    one(db, "INSERT INTO practice (slug, name_en, type, difficulty, description) "
            "VALUES ('t-orphan', 'x', 'kriya', 1, 'x') RETURNING id")
    assert one(db, "SELECT COUNT(*) FROM v_missing_subtype WHERE slug = 't-orphan'") == 1


def test_bad_breath_ratio_is_rejected(db):
    pid = add_practice(db, "t-breath", kind="pranayama")
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO pranayama (practice_id, breath_ratio) VALUES (%s, 'one to two')", (pid,))


# Weak entities --------------------------------------------------------------------------

def test_step_number_is_unique_per_practice(db):
    pid = add_practice(db, "t-steps")
    db.execute("INSERT INTO step (practice_id, step_no, instruction) VALUES (%s, 1, 'a')", (pid,))
    expect_error(db, errors.UniqueViolation,
                 "INSERT INTO step (practice_id, step_no, instruction) VALUES (%s, 1, 'b')", (pid,))


def test_same_step_number_is_fine_for_another_practice(db):
    first, second = add_practice(db, "t-s1"), add_practice(db, "t-s2")
    db.execute("INSERT INTO step (practice_id, step_no, instruction) VALUES (%s, 1, 'a'), (%s, 1, 'b')", (first, second))


def test_sequence_needs_a_source(db):
    expect_error(db, errors.NotNullViolation,
                 "INSERT INTO sequence (slug, name, description) VALUES ('t-seq', 'x', 'x')")


def test_sequence_duration_is_derived(db):
    pid, src = add_practice(db, "t-seq-p"), add_source(db)
    seq = one(db, "INSERT INTO sequence (slug, name, description, source_id) VALUES ('t-seq', 'x', 'x', %s) RETURNING id", (src,))
    db.execute("INSERT INTO sequence_item (sequence_id, position, practice_id, hold_seconds) "
               "VALUES (%s, 1, %s, 30), (%s, 2, %s, 45)", (seq, pid, seq, pid))
    assert one(db, "SELECT total_seconds FROM v_sequence_summary WHERE sequence_id = %s", (seq,)) == 75


# Recursive link table ---------------------------------------------------------------------

def test_practice_cannot_be_its_own_counter_pose(db):
    pid = add_practice(db, "t-link")
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO practice_link (from_practice_id, to_practice_id, link_type) VALUES (%s, %s, 'counter_pose')",
                 (pid, pid))


# Safety tables ----------------------------------------------------------------------------

def test_contraindication_without_source_is_rejected(db):
    practice, condition = add_practice(db, "t-contra"), add_condition(db)
    expect_error(db, errors.NotNullViolation,
                 "INSERT INTO contraindication (practice_id, condition_id, severity, note, evidence) "
                 "VALUES (%s, %s, 'avoid', 'n', 'guideline')", (practice, condition))


def test_contraindication_with_empty_note_is_rejected(db):
    practice, condition, source = add_practice(db, "t-note"), add_condition(db), add_source(db)
    expect_error(db, errors.CheckViolation,
                 "INSERT INTO contraindication (practice_id, condition_id, source_id, severity, note, evidence) "
                 "VALUES (%s, %s, %s, 'avoid', '', 'guideline')", (practice, condition, source))


def test_category_rule_without_source_is_rejected(db):
    category, condition = add_category(db), add_condition(db)
    expect_error(db, errors.NotNullViolation,
                 "INSERT INTO category_contra (category_id, condition_id, severity, note, evidence) "
                 "VALUES (%s, %s, 'avoid', 'n', 'guideline')", (category, condition))


def test_unknown_severity_is_rejected(db):
    practice, condition, source = add_practice(db, "t-sev"), add_condition(db), add_source(db)
    expect_error(db, errors.InvalidTextRepresentation,
                 "INSERT INTO contraindication (practice_id, condition_id, source_id, severity, note, evidence) "
                 "VALUES (%s, %s, %s, 'safe', 'n', 'guideline')", (practice, condition, source))


# Media and aliases --------------------------------------------------------------------------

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
                 "VALUES (%s, 'https://example.org/c.png', 'alt', 'a', 'All rights reserved', 'p')", (practice,))


def test_norm_key_ignores_diacritics_case_spaces_and_hyphens(db):
    practice = add_practice(db, "t-alias")
    key = one(db, "INSERT INTO alias (practice_id, alias_text) VALUES (%s, 'Vṛkṣ-Āsana Pose') RETURNING norm_key", (practice,))
    assert key == "vrksasanapose"


def test_same_alias_twice_for_one_practice_is_rejected(db):
    practice = add_practice(db, "t-dup")
    db.execute("INSERT INTO alias (practice_id, alias_text) VALUES (%s, 'Tadasana')", (practice,))
    expect_error(db, errors.UniqueViolation,
                 "INSERT INTO alias (practice_id, alias_text) VALUES (%s, 'tāḍāsana')", (practice,))


# Least privilege ------------------------------------------------------------------------------

@pytest.mark.parametrize("table", ["practice", "contraindication", "alias", "sequence"])
def test_app_role_can_read_but_not_write(db, table):
    can = lambda right: one(db, "SELECT has_table_privilege('yoga_app', %s, %s)", (table, right))  # noqa: E731
    assert can("SELECT")
    assert not can("INSERT")
    assert not can("UPDATE")
    assert not can("DELETE")


def test_app_role_cannot_create_tables(db):
    assert not one(db, "SELECT has_schema_privilege('yoga_app', 'public', 'CREATE')")


def test_variation_borrows_the_nearest_ancestor_picture(db):
    parent = add_practice(db, "t-pic-parent")
    child = add_practice(db, "t-pic-child", parent_id=parent)
    db.execute("INSERT INTO media (practice_id, url, alt_text, author, licence, source_url, is_primary) "
               "VALUES (%s, 'https://example.org/p.jpg', 'alt', 'author', 'CC-BY', 'page', true)", (parent,))
    row = db.execute("SELECT url, inherited FROM v_practice_image WHERE practice_id = %s", (child,)).fetchone()
    assert row == ("https://example.org/p.jpg", True)


def test_flaticon_licence_is_accepted(db):
    practice = add_practice(db, "t-flaticon")
    db.execute("INSERT INTO media (practice_id, url, alt_text, author, licence, source_url) "
               "VALUES (%s, 'https://example.org/f.png', 'alt', 'Flaticon', 'Flaticon', 'page')", (practice,))
