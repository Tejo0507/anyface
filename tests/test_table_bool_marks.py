from anyface.results import csv_cell, table_block, table_cell


def test_true_and_false_are_marks():
    assert table_cell(True) == (
        '<td dir="auto"><span aria-hidden="true">✓</span>'
        '<span class="sr-only">true</span></td>'
    )
    assert table_cell(False) == (
        '<td dir="auto"><span aria-hidden="true">–</span>'
        '<span class="sr-only">false</span></td>'
    )


def test_empty_cell_differs_from_false():
    assert table_cell(None) == '<td dir="auto"></td>'
    assert table_cell(None) != table_cell(False)


def test_copy_and_csv_keep_the_words():
    body = table_block([{"ok": True}, {"ok": False}])
    assert "true" in body
    assert "false" in body
    assert csv_cell(True) == "true"
    assert csv_cell(False) == "false"
