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
"""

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


def encode(data: bytes, seed: str) -> str:
    alphabet = shuffled_alphabet(seed)
    out = []
    for byte in data:
        out.append(alphabet[byte // 58])
        out.append(alphabet[byte % 58])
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
    out = bytearray()
    erasures = []
    for i in range(0, len(chars), 2):
        hi = index.get(chars[i])
        lo = index.get(chars[i + 1])
        value = hi * 58 + lo if hi is not None and lo is not None else None
        if value is None or value > 255:
            out.append(0)
            erasures.append(i // 2)
        else:
            out.append(value)
    return bytes(out), erasures
