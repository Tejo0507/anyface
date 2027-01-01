from anyface.uploads import safe_filename


def test_a_long_chinese_name_fits_in_bytes_and_keeps_its_ending():
    name = safe_filename("写" * 100 + ".pdf")
    assert len(name.encode()) <= 255
    assert name.endswith(".pdf")


def test_a_long_emoji_name_fits_in_bytes_and_keeps_its_ending():
    name = safe_filename("\U0001f600" * 100 + ".png")
    assert len(name.encode()) <= 255
    assert name.endswith(".png")
    assert "\ufffd" not in name


def test_short_and_ascii_names_are_unchanged():
    assert safe_filename("notes.pdf") == "notes.pdf"
    assert len(safe_filename("a" * 200 + ".pdf")) == 150
