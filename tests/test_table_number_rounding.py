from anyface.results import csv_cell, table_block, table_cell


def cell(value):
    return f'<td class="number" dir="auto">{value}</td>'


def test_price_hides_float_noise():
    assert table_cell(0.1 + 0.2) == cell("0.3")


def test_very_small_and_large_numbers():
    assert table_cell(1.23456789012345e-20) == cell("1.23456789012e-20")
    assert table_cell(1.23456789012345e20) == cell("1.23456789012e+20")


def test_long_whole_number_stays_exact():
    value = 123456789012345678901234567890
    assert table_cell(value) == cell(str(value))


def test_csv_and_copy_keep_exact_value():
    body = table_block([{"price": 0.1 + 0.2}])
    assert "0.30000000000000004" in body
    assert csv_cell(0.1 + 0.2) == "0.30000000000000004"
