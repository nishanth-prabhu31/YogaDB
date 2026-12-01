"""The safety matrix: every case of ADR-012 (which rule wins) and ADR-013 (no known rule).

Tree used below:   base  ->  child  ->  grandchild   (variation of)
"""

import pytest

from conftest import add_category, add_category_rule, add_condition, add_practice, add_rule, add_source, label, one, tag


@pytest.fixture
def world(db):
    base = add_practice(db, "t-base")
    child = add_practice(db, "t-child", parent_id=base)
    grandchild = add_practice(db, "t-grandchild", parent_id=child)
    return {"db": db, "base": base, "child": child, "grandchild": grandchild,
            "cond": add_condition(db, "t-glaucoma"), "other": add_condition(db, "t-knee"),
            "src": add_source(db), "src2": one(db, "INSERT INTO source (title, src_type) VALUES ('Second', 'book') RETURNING id"),
            "inversion": add_category(db, "t-inversion")}


def test_no_rule_gives_no_known_rule_not_safe(world):
    w = world
    assert label(w["db"], w["base"], [w["cond"]]) == "no known rule"


def test_no_conditions_chosen_gives_no_known_rule(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "avoid")
    assert label(w["db"], w["base"], []) == "no known rule"


def test_own_rule_applies(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "modify")
    assert label(w["db"], w["base"], [w["cond"]]) == "modify"


def test_rule_for_another_condition_does_not_apply(world):
    w = world
    add_rule(w["db"], w["base"], w["other"], w["src"], "avoid")
    assert label(w["db"], w["base"], [w["cond"]]) == "no known rule"


def test_child_inherits_parent_rule(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "avoid")
    assert label(w["db"], w["child"], [w["cond"]]) == "avoid"


def test_grandchild_inherits_through_two_levels(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "caution")
    assert label(w["db"], w["grandchild"], [w["cond"]]) == "caution"
    origin = one(w["db"], "SELECT rule_level FROM v_effective_contra WHERE practice_id = %s AND condition_id = %s",
                 (w["grandchild"], w["cond"]))
    assert origin == "ancestor"


def test_nearest_ancestor_wins_over_further_one(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "avoid")
    add_rule(w["db"], w["child"], w["cond"], w["src"], "caution")
    assert label(w["db"], w["grandchild"], [w["cond"]]) == "caution"


def test_own_rule_may_relax_the_parent_rule(world):
    # ADR-004: a wall-supported variation can carry its own milder rule on purpose.
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "avoid")
    add_rule(w["db"], w["child"], w["cond"], w["src"], "modify")
    assert label(w["db"], w["child"], [w["cond"]]) == "modify"


def test_own_rule_beats_a_stricter_category_rule(world):
    w = world
    tag(w["db"], w["base"], w["inversion"])
    add_category_rule(w["db"], w["inversion"], w["cond"], w["src"], "avoid")
    add_rule(w["db"], w["base"], w["cond"], w["src"], "caution")
    assert label(w["db"], w["base"], [w["cond"]]) == "caution"


def test_category_rule_applies_when_there_is_no_own_rule(world):
    w = world
    tag(w["db"], w["base"], w["inversion"])
    add_category_rule(w["db"], w["inversion"], w["cond"], w["src"], "avoid")
    assert label(w["db"], w["base"], [w["cond"]]) == "avoid"


def test_child_reached_by_its_ancestors_category(world):
    # OQ5 gap (a): the child is not tagged inversion but its parent is.
    w = world
    tag(w["db"], w["base"], w["inversion"])
    add_category_rule(w["db"], w["inversion"], w["cond"], w["src"], "avoid")
    assert label(w["db"], w["child"], [w["cond"]]) == "avoid"


def test_worst_of_ancestor_and_category_rule_wins(world):
    # OQ5 gap (b): the parent's caution must not hide an avoid category rule.
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "caution")
    tag(w["db"], w["child"], w["inversion"])
    add_category_rule(w["db"], w["inversion"], w["cond"], w["src"], "avoid")
    assert label(w["db"], w["child"], [w["cond"]]) == "avoid"


def test_worst_source_wins_when_two_sources_disagree(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "caution")
    add_rule(w["db"], w["base"], w["cond"], w["src2"], "avoid")
    assert label(w["db"], w["base"], [w["cond"]]) == "avoid"


def test_worst_condition_wins_across_several_conditions(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "caution")
    add_rule(w["db"], w["base"], w["other"], w["src"], "avoid")
    assert label(w["db"], w["base"], [w["cond"], w["other"]]) == "avoid"


def test_checker_returns_exactly_one_row_per_practice(world):
    w = world
    add_rule(w["db"], w["base"], w["cond"], w["src"], "caution")
    add_rule(w["db"], w["base"], w["other"], w["src"], "avoid")
    rows = one(w["db"], "SELECT COUNT(*) FROM condition_check(%s::integer[]) WHERE practice_id = %s",
               ([w["cond"], w["other"]], w["base"]))
    assert rows == 1


def test_lineage_view_survives_a_loop(db):
    # A loop can only be made by updating rows; the depth limit must still stop the recursive CTE.
    a = add_practice(db, "t-loop-a")
    b = add_practice(db, "t-loop-b", parent_id=a)
    db.execute("UPDATE practice SET parent_id = %s WHERE id = %s", (b, a))
    depth = one(db, "SELECT MAX(depth) FROM v_practice_lineage WHERE practice_id = %s", (a,))
    assert depth == 10
