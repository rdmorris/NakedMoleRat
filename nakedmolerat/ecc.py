"""Layer 2 — Data Resilience: Reed-Solomon error correction.

NSYM = 80 parity bytes per 255-byte codeword corrects up to 40 byte errors
per codeword (~15.7% of all bytes), within the spec's 15-20% target. Known
erasure positions (e.g. characters the Base58 layer could not decode) count
half as much as errors, so passing them in raises effective capacity.
"""

from reedsolo import ReedSolomonError, RSCodec

NSYM = 80

_codec = RSCodec(NSYM)


class ECCError(Exception):
    """Raised when corruption exceeds Reed-Solomon correction capacity."""


def encode(data: bytes) -> bytes:
    return bytes(_codec.encode(bytearray(data)))


def decode(data: bytes, erase_pos=None) -> bytes:
    try:
        decoded, _, _ = _codec.decode(bytearray(data), erase_pos=erase_pos or [])
    except ReedSolomonError as exc:
        raise ECCError(f"too many errors to recover: {exc}") from exc
    return bytes(decoded)
