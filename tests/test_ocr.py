import random

import cv2
import numpy as np
import pytest
from click.testing import CliRunner

from nakedmolerat import base58_custom, ocr
from nakedmolerat.cli import main

PASSWORD = "correct horse battery staple"
SEED = "molerat-dictionary-seed"


def test_preprocess_binarizes_and_removes_shadow(tmp_path):
    # Horizontal lighting gradient (fake shadow) with thin "ink" strokes --
    # strokes must be narrower than the adaptive block size, like real glyphs
    gradient = np.tile(np.linspace(120, 250, 200, dtype=np.uint8), (200, 1))
    for row in (85, 100, 115):
        gradient[row : row + 3, 40:160] = 10
    path = tmp_path / "scan.png"
    cv2.imwrite(str(path), gradient)

    binary = ocr.preprocess(path)

    assert binary.shape == gradient.shape
    assert set(np.unique(binary)) <= {0, 255}
    ink = np.concatenate([binary[row : row + 3, 40:160].ravel() for row in (85, 100, 115)])
    assert (ink == 0).mean() > 0.9  # ink survives
    # The gradient itself must be erased to white (interior, away from
    # borders where the adaptive window is padded)
    assert (binary[20:60, 30:70] == 255).mean() > 0.95
    assert (binary[140:180, 130:170] == 255).mean() > 0.95


def test_preprocess_unreadable_image_raises(tmp_path):
    missing = tmp_path / "nope.png"
    missing.write_bytes(b"not an image")
    with pytest.raises(ocr.OCRError):
        ocr.preprocess(missing)


def test_tesseract_config_is_locked_down(monkeypatch):
    captured = {}

    def fake_image_to_string(image, config=None):
        captured["config"] = config
        return "text"

    monkeypatch.setattr(ocr.pytesseract, "image_to_string", fake_image_to_string)
    assert ocr.extract_text(np.zeros((10, 10), dtype=np.uint8)) == "text"

    config = captured["config"]
    assert "--psm 6" in config
    whitelist = config.split("tessedit_char_whitelist=")[1]
    assert base58_custom.BASE58_ALPHABET in whitelist
    for structural in "0:#=":
        assert structural in whitelist
    assert "O" not in whitelist.replace(base58_custom.BASE58_ALPHABET, "")


def test_scan_command_end_to_end(tmp_path, monkeypatch):
    """Full pipeline with a mocked Tesseract returning OCR-damaged text:
    a dropped line plus scattered character errors must still recover."""
    runner = CliRunner()
    rng = random.Random(31337)
    payload = bytes(rng.randrange(256) for _ in range(512))

    src = tmp_path / "secret.bin"
    src.write_bytes(payload)
    paper_file = tmp_path / "paper.txt"
    result = runner.invoke(main, [
        "encode", "-i", str(src), "-o", str(paper_file),
        "-p", PASSWORD, "-s", SEED,
    ])
    assert result.exit_code == 0, result.output

    # Simulate OCR damage: drop one data line, corrupt a few payload chars
    lines = paper_file.read_text().splitlines()
    data_indices = [i for i, l in enumerate(lines) if not l.startswith("#")]
    del lines[data_indices[2]]
    damaged = []
    for line in lines:
        if not line.startswith("#") and ":" in line:
            chars = list(line)
            start = line.index(":") + 1
            payload_cols = [c for c in range(start, len(chars))
                            if chars[c] in base58_custom.BASE58_ALPHABET]
            for col in rng.sample(payload_cols, max(1, len(payload_cols) // 50)):
                chars[col] = rng.choice(
                    base58_custom.BASE58_ALPHABET.replace(chars[col], ""))
            damaged.append("".join(chars))
        else:
            damaged.append(line)
    ocr_text = "\n".join(damaged) + "\n"

    monkeypatch.setattr(ocr.pytesseract, "image_to_string",
                        lambda image, config=None: ocr_text)

    # Real image on disk so preprocess() genuinely runs
    image_path = tmp_path / "photo.png"
    cv2.imwrite(str(image_path), np.full((60, 60), 255, dtype=np.uint8))

    out = tmp_path / "recovered.bin"
    result = runner.invoke(main, [
        "scan", "-i", str(image_path), "-o", str(out),
        "-p", PASSWORD, "-s", SEED,
    ])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == payload


def test_scan_missing_image_fails_cleanly(tmp_path):
    runner = CliRunner()
    result = runner.invoke(main, [
        "scan", "-i", str(tmp_path / "ghost.png"), "-o", str(tmp_path / "x"),
        "-p", "pw", "-s", "s",
    ])
    assert result.exit_code != 0
