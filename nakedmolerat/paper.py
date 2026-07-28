"""Paper layout: line labels, grouping, and reassembly with line-drop protection.

Every data line is prefixed with a 1-based line number ("07: ") and the header
records the total character count. The decoder reassembles the Base58 stream
by label rather than by position, so a line the scanner dropped, tore, or
misread becomes a run of placeholder characters at a known offset — the
Base58 layer reports those as erasures, which Reed-Solomon corrects at twice
the efficiency of unknown-position errors (up to NSYM erased bytes per
255-byte codeword, vs NSYM/2 errors).

Lines are 12 groups of 5 characters (60 data chars, 75 printed columns), so
the page fits 80-column monospaced printing without wrapping.
"""

import math
import re

GROUP_SIZE = 5
GROUPS_PER_LINE = 12
CHARS_PER_LINE = GROUP_SIZE * GROUPS_PER_LINE  # even, so line spans stay byte-aligned

PLACEHOLDER = "?"  # not in the Base58 alphabet -> decoded as an erasure


class PaperError(Exception):
    """Raised when a scanned page cannot be reassembled at all."""


def format_paper(text: str) -> str:
    n_lines = max(1, math.ceil(len(text) / CHARS_PER_LINE))
    width = len(str(n_lines))
    # "chars"/"rows" use only Base58-safe letters, so the scan command's OCR
    # whitelist can reproduce this line ("lines" contains 'l', which Base58
    # excludes and Tesseract is therefore forbidden from emitting).
    header = (
        "# NakedMoleRat v1 paper backup -- print in a monospaced font\n"
        f"# chars={len(text)} rows={n_lines}\n"
        "# Recover: nakedmolerat decode -i <file> -o <out> -p <password> -s <seed>\n"
    )
    lines = []
    for i in range(n_lines):
        chunk = text[i * CHARS_PER_LINE : (i + 1) * CHARS_PER_LINE]
        groups = [chunk[j : j + GROUP_SIZE] for j in range(0, len(chunk), GROUP_SIZE)]
        lines.append(f"{i + 1:0{width}d}: " + " ".join(groups))
    return header + "\n".join(lines) + "\n"


# Lenient: OCR may drop the leading '#' or squeeze whitespace, and pages
# printed before v0.2.1 say "lines=" instead of "rows="
_META_RE = re.compile(r"chars\s*=\s*(\d+)\s*(?:rows|lines|ines)\s*=\s*(\d+)")
# Lenient separator: OCR often reads ':' as ';', '.', or ','
_LINE_RE = re.compile(r"^\s*(\d{1,6})\s*[:;.,]\s*(.*)$")


def parse_paper(raw: str) -> str:
    """Reassemble the Base58 stream from a scanned page.

    Returns a string whose unreadable spans are PLACEHOLDER characters.
    """
    total_chars = None
    total_lines = None
    payloads = {}
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        meta = _META_RE.search(stripped)
        if meta:
            total_chars, total_lines = int(meta.group(1)), int(meta.group(2))
            continue
        if stripped.startswith("#"):
            continue
        match = _LINE_RE.match(line)
        if not match:
            continue  # unreadable label: the line's span stays erased
        idx = int(match.group(1))
        payload = "".join(match.group(2).split())
        if idx in payloads:
            if payloads[idx] != payload:
                payloads[idx] = None  # conflicting duplicates: trust neither
        else:
            payloads[idx] = payload

    if total_chars is None:
        # Header lost: infer length from the last labeled line.
        if not payloads:
            raise PaperError("no readable data lines found")
        last = max(payloads)
        tail = payloads[last]
        if tail is None:
            raise PaperError(
                "cannot determine backup length: metadata header missing "
                "and final line unreadable"
            )
        total_lines = last
        total_chars = (last - 1) * CHARS_PER_LINE + len(tail)

    out = [PLACEHOLDER] * total_chars
    for idx, payload in payloads.items():
        if payload is None or not 1 <= idx <= total_lines:
            continue
        start = (idx - 1) * CHARS_PER_LINE
        expected = min(CHARS_PER_LINE, total_chars - start)
        if len(payload) != expected:
            continue  # torn line: erasing the whole span beats misaligning it
        out[start : start + expected] = payload
    return "".join(out)
