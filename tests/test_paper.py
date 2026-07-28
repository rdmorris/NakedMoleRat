import pytest

from nakedmolerat import paper

TEXT = "ABCDEFGHJK" * 20  # 200 chars -> 4 lines (60+60+60+20)


def test_roundtrip():
    assert paper.parse_paper(paper.format_paper(TEXT)) == TEXT


def test_lines_fit_80_columns_and_are_labeled():
    lines = paper.format_paper(TEXT).splitlines()
    data_lines = [l for l in lines if not l.startswith("#")]
    assert len(data_lines) == 4
    assert all(len(l) <= 80 for l in lines)
    assert data_lines[0].startswith("1: ")
    assert data_lines[2].split(":")[1].replace(" ", "") == TEXT[120:180]


def test_dropped_line_becomes_placeholders():
    lines = paper.format_paper(TEXT).splitlines()
    del lines[len(lines) - 3]  # drop data line 2
    result = paper.parse_paper("\n".join(lines))
    assert len(result) == len(TEXT)
    assert result[:60] == TEXT[:60]
    assert result[60:120] == paper.PLACEHOLDER * 60
    assert result[120:] == TEXT[120:]


def test_torn_line_is_fully_erased_not_misaligned():
    lines = paper.format_paper(TEXT).splitlines()
    idx = len(lines) - 4  # data line 1
    lines[idx] = lines[idx][:-7]  # scanner lost the end of the line
    result = paper.parse_paper("\n".join(lines))
    assert result[:60] == paper.PLACEHOLDER * 60
    assert result[60:] == TEXT[60:]


def test_conflicting_duplicate_labels_are_erased():
    lines = paper.format_paper(TEXT).splitlines()
    idx = len(lines) - 4
    lines.insert(idx + 1, "1: " + "z" * 60)
    result = paper.parse_paper("\n".join(lines))
    assert result[:60] == paper.PLACEHOLDER * 60
    assert result[60:] == TEXT[60:]


def test_ocr_mangled_separator_still_parses():
    text = paper.format_paper(TEXT).replace("2: ", "2; ", 1)
    assert paper.parse_paper(text) == TEXT


def test_missing_header_falls_back_to_last_line():
    lines = [l for l in paper.format_paper(TEXT).splitlines() if not l.startswith("#")]
    assert paper.parse_paper("\n".join(lines)) == TEXT


def test_missing_header_and_dropped_last_line_truncates():
    # Without the header the length is inferred from the last surviving line,
    # so the stream comes back short; the ECC/AES layers then fail loudly
    # rather than silently returning wrong data (covered in test_pipeline).
    lines = [l for l in paper.format_paper(TEXT).splitlines() if not l.startswith("#")]
    assert paper.parse_paper("\n".join(lines[:-1])) == TEXT[:180]


def test_missing_header_and_unreadable_last_line_raises():
    lines = [l for l in paper.format_paper(TEXT).splitlines() if not l.startswith("#")]
    lines.append("4: " + "z" * 60)  # conflicts with the real line 4
    with pytest.raises(paper.PaperError):
        paper.parse_paper("\n".join(lines))


def test_garbage_input_raises():
    with pytest.raises(paper.PaperError):
        paper.parse_paper("just some\nrandom text\n")
