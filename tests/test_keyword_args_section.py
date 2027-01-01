from anyface.docstrings import parse_docstring


def help_for(doc):
    return parse_docstring(doc)[1]


def test_google_keyword_args_section():
    doc = chr(10).join(
        [
            "Greet someone.",
            "",
            "Args:",
            "    name: Who to greet.",
            "",
            "Keyword Args:",
            "    excited: Add a mark.",
        ]
    )
    assert help_for(doc) == {
        "name": "Who to greet.",
        "excited": "Add a mark.",
    }


def test_google_keyword_arguments_section():
    doc = chr(10).join(
        [
            "Args:",
            "    name: Who to greet.",
            "Keyword Arguments:",
            "    excited: Add a mark.",
        ]
    )
    assert help_for(doc)["excited"] == "Add a mark."


def test_numpy_other_parameters_section():
    doc = chr(10).join(
        [
            "Parameters",
            "----------",
            "name : str",
            "    Who to greet.",
            "",
            "Other Parameters",
            "----------------",
            "excited : bool",
            "    Add a mark.",
        ]
    )
    assert help_for(doc) == {
        "name": "Who to greet.",
        "excited": "Add a mark.",
    }
