import random

import pytest
from click.testing import CliRunner

from nakedmolerat import base58_custom
from nakedmolerat.cli import main

PASSWORD = "correct horse battery staple"
SEED = "molerat-dictionary-seed"


@pytest.fixture
def runner():
    return CliRunner()


def _encode_file(runner, tmp_path, payload):
    src = tmp_path / "secret.bin"
    src.write_bytes(payload)
    paper = tmp_path / "paper.txt"
    result = runner.invoke(main, [
        "encode", "-i", str(src), "-o", str(paper),
        "-p", PASSWORD, "-s", SEED,
    ])
    assert result.exit_code == 0, result.output
    return paper


def _decode_file(runner, tmp_path, paper):
    out = tmp_path / "recovered.bin"
    result = runner.invoke(main, [
        "decode", "-i", str(paper), "-o", str(out),
        "-p", PASSWORD, "-s", SEED,
    ])
    return result, out


def test_clean_roundtrip(runner, tmp_path):
    payload = bytes(random.Random(0).randrange(256) for _ in range(2048))
    paper = _encode_file(runner, tmp_path, payload)
    result, out = _decode_file(runner, tmp_path, paper)
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == payload


def _payload_positions(lines):
    """(line_index, column) of every Base58 data character, skipping labels."""
    positions = []
    for li, line in enumerate(lines):
        if line.startswith("#") or ":" not in line:
            continue
        for ci in range(line.index(":") + 1, len(line)):
            if line[ci] in base58_custom.BASE58_ALPHABET:
                positions.append((li, ci))
    return positions


def test_roundtrip_survives_5_percent_corruption(runner, tmp_path):
    """Corrupt 5% of the Base58 characters; Reed-Solomon must recover."""
    rng = random.Random(1234)
    payload = bytes(rng.randrange(256) for _ in range(1024))
    paper_file = _encode_file(runner, tmp_path, payload)

    lines = [list(l) for l in paper_file.read_text().splitlines()]
    positions = _payload_positions(["".join(l) for l in lines])
    n_corrupt = int(len(positions) * 0.05)
    assert n_corrupt > 0
    for li, ci in rng.sample(positions, n_corrupt):
        original = lines[li][ci]
        lines[li][ci] = rng.choice(base58_custom.BASE58_ALPHABET.replace(original, ""))
    paper_file.write_text("\n".join("".join(l) for l in lines) + "\n")

    result, out = _decode_file(runner, tmp_path, paper_file)
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == payload


def test_roundtrip_survives_dropped_line(runner, tmp_path):
    """OCR losing an entire line must not shift the rest of the stream."""
    rng = random.Random(77)
    payload = bytes(rng.randrange(256) for _ in range(1024))
    paper_file = _encode_file(runner, tmp_path, payload)

    lines = paper_file.read_text().splitlines()
    data_indices = [i for i, l in enumerate(lines) if not l.startswith("#")]
    del lines[rng.choice(data_indices[:-1])]
    paper_file.write_text("\n".join(lines) + "\n")

    result, out = _decode_file(runner, tmp_path, paper_file)
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == payload


def test_roundtrip_survives_dropped_line_plus_corruption(runner, tmp_path):
    """A dropped line combined with 3% scattered character damage."""
    rng = random.Random(5150)
    payload = bytes(rng.randrange(256) for _ in range(1024))
    paper_file = _encode_file(runner, tmp_path, payload)

    lines = paper_file.read_text().splitlines()
    data_indices = [i for i, l in enumerate(lines) if not l.startswith("#")]
    del lines[data_indices[3]]
    line_lists = [list(l) for l in lines]
    positions = _payload_positions(lines)
    for li, ci in rng.sample(positions, int(len(positions) * 0.03)):
        original = line_lists[li][ci]
        line_lists[li][ci] = rng.choice(base58_custom.BASE58_ALPHABET.replace(original, ""))
    paper_file.write_text("\n".join("".join(l) for l in line_lists) + "\n")

    result, out = _decode_file(runner, tmp_path, paper_file)
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == payload


def test_missing_header_and_last_line_fails_loudly(runner, tmp_path):
    """Truncation the paper layer can't detect must still fail, not corrupt."""
    paper_file = _encode_file(runner, tmp_path, b"do not silently truncate me" * 10)
    lines = [l for l in paper_file.read_text().splitlines() if not l.startswith("#")]
    paper_file.write_text("\n".join(lines[:-1]) + "\n")
    result, _ = _decode_file(runner, tmp_path, paper_file)
    assert result.exit_code != 0


def test_wrong_password_fails_cleanly(runner, tmp_path):
    paper = _encode_file(runner, tmp_path, b"top secret")
    out = tmp_path / "recovered.bin"
    result = runner.invoke(main, [
        "decode", "-i", str(paper), "-o", str(out),
        "-p", "wrong password", "-s", SEED,
    ])
    assert result.exit_code != 0
    assert "wrong password or corrupted" in result.output


def test_wrong_seed_fails_cleanly(runner, tmp_path):
    paper = _encode_file(runner, tmp_path, b"top secret")
    out = tmp_path / "recovered.bin"
    result = runner.invoke(main, [
        "decode", "-i", str(paper), "-o", str(out),
        "-p", PASSWORD, "-s", "not-the-seed",
    ])
    assert result.exit_code != 0


def test_empty_file_roundtrip(runner, tmp_path):
    paper = _encode_file(runner, tmp_path, b"")
    result, out = _decode_file(runner, tmp_path, paper)
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == b""
