import enum

import pytest

from anyface.convert import pick_choice


class Size(enum.Enum):
    SMALL = "s"
    EXTRA_LARGE = "xl"


def test_a_dashed_spelling_picks_the_enum_member():
    assert pick_choice("EXTRA-LARGE", list(Size)) is Size.EXTRA_LARGE


def test_a_dashed_spelling_picks_the_literal():
    assert pick_choice("extra-large", ["small", "extra_large"]) == "extra_large"
    assert pick_choice("extra_large", ["small", "extra-large"]) == "extra-large"


def test_an_exact_match_still_wins_over_the_other_spelling():
    assert pick_choice("a-b", ["a_b", "a-b"]) == "a-b"
    assert pick_choice("a_b", ["a-b", "a_b"]) == "a_b"


def test_a_spelling_that_could_mean_two_choices_is_an_error():
    with pytest.raises(ValueError, match="is not one of"):
        pick_choice("x-y-z", ["x-y_z", "x_y-z"])
