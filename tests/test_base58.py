import random

import pytest

from nakedmolerat import base58_custom


def test_roundtrip():
    rng = random.Random(99)
    data = bytes(rng.randrange(256) for _ in range(1000))
    text = base58_custom.encode(data, "seed")
    decoded, erasures = base58_custom.decode(text, "seed")
    assert decoded == data
    assert erasures == []


def test_shuffle_is_deterministic_permutation():
    a = base58_custom.shuffled_alphabet("some seed")
    b = base58_custom.shuffled_alphabet("some seed")
    assert a == b
    assert sorted(a) == sorted(base58_custom.BASE58_ALPHABET)
    assert a != base58_custom.BASE58_ALPHABET  # actually shuffled


def test_different_seeds_differ():
    assert (
        base58_custom.shuffled_alphabet("seed-one")
        != base58_custom.shuffled_alphabet("seed-two")
    )
    text = base58_custom.encode(b"same bytes", "seed-one")
    decoded, _ = base58_custom.decode(text, "seed-two")
    assert decoded != b"same bytes"


def test_whitespace_ignored():
    data = b"hello world"
    text = base58_custom.encode(data, "s")
    spaced = " ".join(text[i : i + 4] for i in range(0, len(text), 4)) + "\n"
    decoded, erasures = base58_custom.decode(spaced, "s")
    assert decoded == data
    assert erasures == []


def test_invalid_char_reported_as_erasure():
    data = bytes(range(10))
    text = list(base58_custom.encode(data, "s"))
    text[6] = "?"  # damages byte 3
    decoded, erasures = base58_custom.decode("".join(text), "s")
    assert erasures == [3]
    assert decoded[3] == 0
    assert decoded[:3] == data[:3] and decoded[4:] == data[4:]


def test_rotation_masks_byte_boundary_pattern():
    """Without rotation the high digit of every pair uses only 5 symbols
    (256 < 5*58), printing a repeating vertical pattern. Rotation must
    spread it across most of the alphabet while round-tripping exactly."""
    rng = random.Random(2024)
    data = bytes(rng.randrange(256) for _ in range(512))
    text = base58_custom.encode(data, "rotation-seed")
    high_digit_chars = set(text[0::2])
    assert len(high_digit_chars) > 40  # was exactly <= 5 before rotation
    decoded, erasures = base58_custom.decode(text, "rotation-seed")
    assert decoded == data
    assert erasures == []


def test_rotation_is_deterministic():
    data = b"stable output matters for paper"
    assert base58_custom.encode(data, "s") == base58_custom.encode(data, "s")
    offsets = base58_custom._rotation_offsets("s")
    sample = [next(offsets) for _ in range(1000)]
    assert all(0 <= o < 58 for o in sample)
    fresh = base58_custom._rotation_offsets("s")  # each generator restarts at 0
    assert [next(fresh) for _ in range(1000)] == sample


def test_odd_length_rejected():
    with pytest.raises(base58_custom.Base58Error):
        base58_custom.decode("abc", "s")
