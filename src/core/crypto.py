"""Password-based authenticated encryption (scrypt + AES-256-GCM).

Never roll your own crypto: this module only wires together vetted primitives from the
`cryptography` library.
"""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from src.core.errors import CorruptMessageError, WrongPasswordError

SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
# scrypt cost parameters (~64 MiB memory, well below a second on a desktop).
SCRYPT_N = 2**16
SCRYPT_R = 8
SCRYPT_P = 1

OVERHEAD = SALT_SIZE + NONCE_SIZE + TAG_SIZE


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return kdf.derive(password.encode("utf-8"))


def encrypt(plaintext: bytes, password: str) -> bytes:
    """Return salt || nonce || ciphertext+tag."""
    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)
    key = _derive_key(password, salt)
    return salt + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def decrypt(blob: bytes, password: str) -> bytes:
    if len(blob) < OVERHEAD:
        raise CorruptMessageError()
    salt = blob[:SALT_SIZE]
    nonce = blob[SALT_SIZE : SALT_SIZE + NONCE_SIZE]
    ciphertext = blob[SALT_SIZE + NONCE_SIZE :]
    key = _derive_key(password, salt)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, None)
    except InvalidTag as exc:
        raise WrongPasswordError() from exc
