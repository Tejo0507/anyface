import math

from anyface.results import csv_cell, table_block, table_cell


def test_table_cell_shows_infinity_and_nan_instead_of_empty():
    assert "inf" in table_cell(float("inf"))
    assert "-inf" in table_cell(float("-inf"))
    assert "NaN" in table_cell(float("nan"))


def test_table_cell_still_shows_none_as_empty():
    assert table_cell(None) == '<td dir="auto"></td>'


def test_table_block_distinguishes_infinity_nan_and_missing():
    rows = [
        {"value": float("inf")},
        {"value": float("-inf")},
        {"value": float("nan")},
        {"value": None},
    ]
    html = table_block(rows)
    assert "inf" in html
    assert "-inf" in html
    assert "NaN" in html
    # The None row must still render an empty cell, distinct from the others.
    assert '<td dir="auto"></td>' in html


def test_csv_cells_distinguish_infinity_nan_and_missing():
    assert csv_cell(float("inf")) == "inf"
    assert csv_cell(float("-inf")) == "-inf"
    assert csv_cell(float("nan")) == "NaN"
    assert csv_cell(None) == ""


def test_finite_numbers_are_unchanged():
    assert table_cell(1.5) == '<td class="number" dir="auto">1.5</td>'
    assert csv_cell(3) == "3"