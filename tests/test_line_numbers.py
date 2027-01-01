from anyface.results import output_block


def test_long_text_has_line_numbers():
    text = chr(10).join(f"line {number}" for number in range(1, 26))
    body = output_block(text)
    assert '<pre class="numbered" dir="auto">' in body
    assert body.count('<span class="line" dir="auto">') == 25
    assert '<span class="line" dir="auto">line 25</span>' in body


def test_copy_source_is_the_plain_text():
    text = chr(10).join(f"line {number}" for number in range(1, 26))
    body = output_block(text)
    assert body.index("<pre hidden") < body.index('<pre class="numbered"')
    assert text in body


def test_short_text_has_no_line_numbers():
    body = output_block("one" + chr(10) + "two")
    assert "numbered" not in body


def test_addresses_stay_clickable():
    lines = ["see https://example.com/docs"] + ["x"] * 24
    body = output_block(chr(10).join(lines))
    assert '<a href="https://example.com/docs"' in body
