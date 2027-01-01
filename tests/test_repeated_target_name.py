from anyface.launcher import split_target


def test_a_repeated_name_is_used_once():
    assert split_target("tools.py:greet,greet") == ("tools.py", ["greet"])


def test_the_order_typed_is_kept():
    source, names = split_target("tools.py:wave,greet,wave")
    assert source == "tools.py"
    assert names == ["wave", "greet"]
