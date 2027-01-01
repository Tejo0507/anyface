import pytest

from anyface.convert import to_int


@pytest.mark.parametrize(
    ("text", "number"),
    [("0xff", 255), ("0b1010", 10), ("0o17", 15), ("-0x10", -16), ("007", 7), ("1_000", 1000)],
)
def test_whole_numbers_in_other_bases(text, number):
    assert to_int(text) == number


def test_a_wrong_hexadecimal_number_is_refused():
    with pytest.raises(ValueError, match="is not a whole number"):
        to_int("0xzz")
