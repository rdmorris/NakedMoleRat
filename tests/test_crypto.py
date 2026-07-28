import pytest

from nakedmolerat import crypto


def test_roundtrip():
    data = b"attack at dawn \x00\xff binary ok"
    blob = crypto.encrypt(data, "hunter2")
    assert crypto.decrypt(blob, "hunter2") == data


def test_blob_layout_and_uniqueness():
    blob1 = crypto.encrypt(b"x", "pw")
    blob2 = crypto.encrypt(b"x", "pw")
    assert blob1 != blob2  # fresh salt + nonce every time
    assert len(blob1) == crypto.SALT_SIZE + crypto.NONCE_SIZE + 1 + 16


def test_wrong_password_rejected():
    blob = crypto.encrypt(b"secret", "right")
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt(blob, "wrong")


def test_tampered_ciphertext_rejected():
    blob = bytearray(crypto.encrypt(b"secret", "pw"))
    blob[-1] ^= 0x01
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt(bytes(blob), "pw")


def test_short_blob_rejected():
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt(b"too short", "pw")
