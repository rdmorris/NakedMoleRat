"""Layer 3 — OCR Transport: seeded Base58 encoding.

The 58-character homoglyph-free alphabet is shuffled with a Fisher-Yates
permutation driven by HKDF-SHA256 output derived from the user's seed —
deterministic across machines and Python versions (no random.Random).

Each byte maps to exactly two Base58 digits (value = 58*hi + lo). Fixed-width
symbol pairs mean a damaged character corrupts only its own byte instead of
scrambling the whole message the way big-integer Base58 would, which is what
lets the Reed-Solomon layer repair scanner damage. Characters outside the
alphabet (or pairs above 255) are decoded as zero and reported as erasure
positions for the ECC layer.

Because 256 < 5*58, the high digit of each pair would only ever use 5 symbols
of the alphabet, printing a visible repeating pattern that betrays the byte
boundaries. To smooth that entropy, every byte also gets a rotation offset in
[0, 58) drawn from a deterministic counter-mode SHA-256 stream keyed via HKDF
from the same seed; both digits of the pair are rotated through the shuffled
dictionary by that offset before lookup, and un-rotated on decode.
"""

import hashlib
from functools import lru_cache

from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

_HKDF_SALT = b"nakedmolerat/base58-dictionary"
_HKDF_INFO = b"fisher-yates-shuffle"
_STREAM_LEN = 1024  # ~60 bytes needed on average; huge margin for rejection sampling


class Base58Error(Exception):
    """Raised on malformed Base58 input."""


@lru_cache(maxsize=None)
def shuffled_alphabet(seed: str) -> str:
    hkdf = HKDF(algorithm=SHA256(), length=_STREAM_LEN, salt=_HKDF_SALT, info=_HKDF_INFO)
    stream = hkdf.derive(seed.encode("utf-8"))
    chars = list(BASE58_ALPHABET)
    pos = 0
    for i in range(len(chars) - 1, 0, -1):
        bound = i + 1
        limit = 256 - (256 % bound)  # rejection sampling keeps the shuffle unbiased
        while True:
            if pos >= len(stream):
                raise Base58Error("HKDF stream exhausted during shuffle")
            byte = stream[pos]
            pos += 1
            if byte < limit:
                break
        j = byte % bound
        chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)


_ROTATION_INFO = b"per-position-rotation"


@lru_cache(maxsize=None)
def _rotation_key(seed: str) -> bytes:
    hkdf = HKDF(algorithm=SHA256(), length=32, salt=_HKDF_SALT, info=_ROTATION_INFO)
    return hkdf.derive(seed.encode("utf-8"))


def _rotation_offsets(seed: str):
    """Yield an endless, unbiased stream of rotation offsets in [0, 58)."""
    key = _rotation_key(seed)
    limit = 256 - (256 % 58)
    counter = 0
    while True:
        block = hashlib.sha256(key + counter.to_bytes(8, "big")).digest()
        counter += 1
        for byte in block:
            if byte < limit:
                yield byte % 58


def encode(data: bytes, seed: str) -> str:
    alphabet = shuffled_alphabet(seed)
    offsets = _rotation_offsets(seed)
    out = []
    for byte in data:
        rot = next(offsets)
        out.append(alphabet[(byte // 58 + rot) % 58])
        out.append(alphabet[(byte % 58 + rot) % 58])
    return "".join(out)


def decode(text: str, seed: str) -> "tuple[bytes, list[int]]":
    """Decode to (data, erasure_positions). Whitespace is ignored.

    Erasure positions are byte indices where a character was unreadable; the
    byte is emitted as 0 and the caller should hand the positions to ecc.decode.
    """
    alphabet = shuffled_alphabet(seed)
    index = {char: i for i, char in enumerate(alphabet)}
    chars = [c for c in text if not c.isspace()]
    if len(chars) % 2 != 0:
        raise Base58Error(
            f"input has {len(chars)} characters; expected an even count (2 per byte)"
        )
    offsets = _rotation_offsets(seed)
    out = bytearray()
    erasures = []
    for i in range(0, len(chars), 2):
        rot = next(offsets)
        hi = index.get(chars[i])
        lo = index.get(chars[i + 1])
        if hi is not None and lo is not None:
            value = ((hi - rot) % 58) * 58 + ((lo - rot) % 58)
        else:
            value = None
        if value is None or value > 255:
            out.append(0)
            erasures.append(i // 2)
        else:
            out.append(value)
    return bytes(out), erasures
