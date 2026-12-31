"""http(s) addresses in results are clickable links while text stays escaped."""

from __future__ import annotations

from html.parser import HTMLParser

from anyface.results import table_cell, text_block


class _PreText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_pre = False
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "pre":
            self.in_pre = True

    def handle_endtag(self, tag):
        if tag == "pre":
            self.in_pre = False

    def handle_data(self, data):
        if self.in_pre:
            self.parts.append(data)


def _plain_pre(html: str) -> str:
    parser = _PreText()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def test_text_block_linkifies_http_and_https_with_new_tab():
    html = text_block("See https://example.com and http://example.org/docs for details.")
    assert '<a href="https://example.com" target="_blank" rel="noopener noreferrer">https://example.com</a>' in html
    assert '<a href="http://example.org/docs" target="_blank" rel="noopener noreferrer">http://example.org/docs</a>' in html
    assert "See " in html and " for details." in html


def test_table_cell_linkifies_url_and_escapes_surrounding_text():
    html = table_cell("See <https://example.com/a?x=1&y=2> now")
    assert '<a href="https://example.com/a?x=1&amp;y=2" target="_blank" rel="noopener noreferrer">' in html
    assert "&lt;" in html and "&gt;" in html
    assert "<https://" not in html


def test_quotes_and_angle_brackets_are_escaped():
    text = 'See "https://example.com/a" and https://example.com/?q=<b>'
    html = text_block(text)
    assert "&quot;" in html
    assert "&lt;b&gt;" in html
    assert "<b>" not in html
    assert "https://example.com/a" in html


def test_javascript_and_other_schemes_are_not_links():
    html = text_block("javascript:alert(1) file:///etc/passwd https://example.com")
    assert '<a href="javascript:' not in html
    assert '<a href="file:' not in html
    assert html.count("<a ") == 1
    assert "https://example.com" in html


def test_trailing_punctuation_is_not_part_of_the_link():
    html = text_block("Read https://example.com/path. (Also https://example.com/a)")
    assert 'href="https://example.com/path"' in html
    assert 'href="https://example.com/a"' in html
    assert "</a>. (Also " in html
    assert "</a>)" in html


def test_copy_button_preserves_plain_text():
    text = "See https://example.com/a?x=1&y=2."
    assert _plain_pre(text_block(text)) == text
