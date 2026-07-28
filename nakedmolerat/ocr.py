"""Optical ingestion: photographed/scanned backup -> raw paper text.

Pipeline: grayscale load -> Gaussian adaptive threshold (erases shadows and
uneven lighting, isolates ink) -> Tesseract with a strict character whitelist
so it can never hallucinate punctuation or homoglyphs outside our alphabet.

The returned text still contains line labels and header lines; hand it to
paper.parse_paper, which uses them for line-drop recovery.
"""

import cv2
import pytesseract

from .base58_custom import BASE58_ALPHABET

ADAPTIVE_BLOCK_SIZE = 31
ADAPTIVE_C = 2

# Beyond the Base58 payload, the paper layout needs: '0' (zero-padded line
# labels), ':' (label separator), '#' and '=' (metadata header). Whitespace
# needs no whitelisting -- Tesseract derives it from glyph geometry, not the
# classifier, and a literal space would break pytesseract's config parsing.
_WHITELIST = BASE58_ALPHABET + "0:#="
TESSERACT_CONFIG = f"--psm 6 -c tessedit_char_whitelist={_WHITELIST}"


class OCRError(Exception):
    """Raised when an image cannot be read or OCR cannot run."""


def preprocess(image_path) -> "cv2.typing.MatLike":
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise OCRError(f"could not read image: {image_path}")
    return cv2.adaptiveThreshold(
        image,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        ADAPTIVE_BLOCK_SIZE,
        ADAPTIVE_C,
    )


def extract_text(binary_image) -> str:
    try:
        return pytesseract.image_to_string(binary_image, config=TESSERACT_CONFIG)
    except pytesseract.TesseractNotFoundError as exc:
        raise OCRError(
            "tesseract binary not found -- install it first "
            "(macOS: brew install tesseract)"
        ) from exc


def scan_image(image_path) -> str:
    return extract_text(preprocess(image_path))
