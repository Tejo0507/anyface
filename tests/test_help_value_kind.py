from typing import Annotated, Literal

from anyface.cli import describe
from anyface.params import build_param


def test_help_says_a_whole_number_for_an_int():
    assert describe(build_param("count", int)) == "(a whole number)"


def test_help_says_a_number_for_a_float():
    assert describe(build_param("ratio", float)) == "(a number)"


def test_help_shows_the_kind_next_to_its_own_help_text():
    param = build_param("count", Annotated[int, "how many"])
    assert describe(param) == "how many (a whole number)"


def test_plain_text_needs_no_hint():
    assert describe(build_param("name", str)) is None
    assert describe(build_param("name", Annotated[str, "who"])) == "who"


def test_a_list_of_choices_needs_no_hint():
    assert describe(build_param("size", Literal["s", "xl"])) is None
