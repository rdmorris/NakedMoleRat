"""Layer 1 — Secure Storage: AES-256-GCM with PBKDF2-HMAC-SHA256 key derivation.

Blob layout: salt (16 bytes) || nonce (12 bytes) || ciphertext+GCM tag.
"""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SALT_SIZE = 16
NONCE_SIZE = 12
KEY_SIZE = 32
PBKDF2_ITERATIONS = 600_000


class DecryptionError(Exception):
    """Raised when decryption fails (wrong password or unrecoverable corruption)."""


def derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=SHA256(),
        length=KEY_SIZE,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode("utf-8"))


def encrypt(data: bytes, password: str) -> bytes:
    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)
    key = derive_key(password, salt)
    ciphertext = AESGCM(key).encrypt(nonce, data, None)
    return salt + nonce + ciphertext


def decrypt(blob: bytes, password: str) -> bytes:
    header = SALT_SIZE + NONCE_SIZE
    if len(blob) < header + 16:  # 16 = minimum GCM tag length
        raise DecryptionError("encrypted blob is too short to be valid")
    salt = blob[:SALT_SIZE]
    nonce = blob[SALT_SIZE:header]
    ciphertext = blob[header:]
    key = derive_key(password, salt)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, None)
    except InvalidTag as exc:
        raise DecryptionError("decryption failed: wrong password or corrupted data") from exc
