import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12


class TokenCipherError(Exception):
    pass


class TokenCipher:
    """AES-256-GCM for Plaid access tokens at rest: base64(nonce + ciphertext + tag)."""

    def __init__(self, key: bytes):
        if len(key) != 32:
            raise TokenCipherError("The token key must be 32 bytes")
        self._aead = AESGCM(key)

    @classmethod
    def from_base64(cls, key: str) -> "TokenCipher":
        try:
            return cls(base64.b64decode(key, validate=True))
        except binascii.Error as error:
            raise TokenCipherError("The token key is not valid base64") from error

    def encrypt(self, token: str) -> str:
        nonce = os.urandom(NONCE_BYTES)
        return base64.b64encode(nonce + self._aead.encrypt(nonce, token.encode(), None)).decode()

    def decrypt(self, sealed: str) -> str:
        raw = base64.b64decode(sealed)
        try:
            return self._aead.decrypt(raw[:NONCE_BYTES], raw[NONCE_BYTES:], None).decode()
        except InvalidTag as error:
            raise TokenCipherError("The token could not be decrypted") from error
