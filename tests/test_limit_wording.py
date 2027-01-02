from anyface.limits import Limits


def test_summary_for_list_says_items():
    assert Limits(max_length=2).summary("list") == "at most 2 items"
    assert Limits(min_length=1, max_length=3).summary("list") == "at least 1 item, at most 3 items"


def test_summary_for_text_says_characters():
    assert Limits(max_length=2).summary("str") == "at most 2 characters"
    assert Limits(min_length=1).summary("str") == "at least 1 character"


def test_summary_singular_and_plural():
    assert Limits(max_length=1).summary("list") == "at most 1 item"
    assert Limits(max_length=1).summary("str") == "at most 1 character"
    assert Limits(min_length=1, max_length=1).summary("str") == "1 character"


def test_summary_for_bytes_says_bytes():
    assert Limits(max_length=4).summary("bytes") == "at most 4 bytes"


def test_error_message_matches_summary():
    limits = Limits(max_length=2)
    assert limits.length_problem([1, 2, 3]) == "must have at most 2 items"
    assert limits.length_problem("abc") == "must have at most 2 characters"