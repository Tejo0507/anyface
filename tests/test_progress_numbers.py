from anyface.progress import progress_text


def test_a_large_total_is_written_out_in_full():
    assert progress_text(1048576, 2000000, "bytes") == "1048576/2000000 (52%) bytes"


def test_a_large_count_without_a_total_is_written_out_in_full():
    assert progress_text(1048576, None, "bytes") == "1048576 bytes"


def test_a_fraction_looks_as_it_did():
    assert progress_text(2.5, 5, "files") == "2.5/5 (50%) files"
    assert progress_text(2.5, None) == "2.5"
