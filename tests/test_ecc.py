import random

import pytest

from nakedmolerat import ecc


def test_roundtrip():
    data = bytes(range(256)) * 3
    assert ecc.decode(ecc.encode(data)) == data


def test_recovers_errors_within_capacity():
    rng = random.Random(42)
    data = bytes(rng.randrange(256) for _ in range(500))
    encoded = bytearray(ecc.encode(data))
    # Corrupt 30 bytes in the first 255-byte codeword (capacity: NSYM/2 = 40)
    for pos in rng.sample(range(255), 30):
        encoded[pos] ^= 0xA5
    assert ecc.decode(bytes(encoded)) == data


def test_erasures_extend_capacity():
    rng = random.Random(7)
    data = bytes(rng.randrange(256) for _ in range(100))
    encoded = bytearray(ecc.encode(data))
    # NSYM erasures (double the plain-error capacity) are still recoverable
    positions = rng.sample(range(len(encoded)), ecc.NSYM)
    for pos in positions:
        encoded[pos] = 0
    assert ecc.decode(bytes(encoded), erase_pos=positions) == data


def test_too_much_corruption_raises():
    rng = random.Random(1)
    data = bytes(rng.randrange(256) for _ in range(150))
    encoded = bytearray(ecc.encode(data))
    for pos in rng.sample(range(len(encoded)), 120):
        encoded[pos] ^= 0xFF
    with pytest.raises(ecc.ECCError):
        ecc.decode(bytes(encoded))
