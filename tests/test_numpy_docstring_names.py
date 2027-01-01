from anyface.docstrings import parse_docstring


def help_for(doc):
    return parse_docstring(doc)[1]


def test_two_names_share_the_text():
    doc = chr(10).join(
        [
            "Parameters",
            "----------",
            "width, height : int",
            "    Size in pixels.",
        ]
    )
    assert help_for(doc) == {
        "width": "Size in pixels.",
        "height": "Size in pixels.",
    }


def test_three_names_share_the_text():
    doc = chr(10).join(
        [
            "Parameters",
            "----------",
            "red, green, blue : int",
            "    One channel, from 0 to 255.",
        ]
    )
    assert help_for(doc) == {
        "red": "One channel, from 0 to 255.",
        "green": "One channel, from 0 to 255.",
        "blue": "One channel, from 0 to 255.",
    }


def test_a_comma_in_the_type_does_not_split_names():
    doc = chr(10).join(
        [
            "Parameters",
            "----------",
            "labels, counts : dict[str, int]",
            "    How often each label appears.",
        ]
    )
    assert help_for(doc) == {
        "labels": "How often each label appears.",
        "counts": "How often each label appears.",
    }
