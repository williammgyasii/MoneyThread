import base64
import os

import pytest

from moneythread.adapters.token_cipher import TokenCipher, TokenCipherError


def a_key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def test_when_a_token_is_encrypted_then_decrypting_returns_it():
    cipher = TokenCipher.from_base64(a_key())

    assert cipher.decrypt(cipher.encrypt("access-sandbox-123")) == "access-sandbox-123"


def test_when_the_same_token_is_encrypted_twice_then_the_ciphertexts_differ():
    cipher = TokenCipher.from_base64(a_key())

    assert cipher.encrypt("access-sandbox-123") != cipher.encrypt("access-sandbox-123")


def test_when_the_ciphertext_is_tampered_with_then_decrypting_fails():
    cipher = TokenCipher.from_base64(a_key())
    sealed = bytearray(base64.b64decode(cipher.encrypt("access-sandbox-123")))
    sealed[-1] ^= 1

    with pytest.raises(TokenCipherError):
        cipher.decrypt(base64.b64encode(bytes(sealed)).decode())


def test_when_decrypted_with_another_key_then_decrypting_fails():
    sealed = TokenCipher.from_base64(a_key()).encrypt("access-sandbox-123")

    with pytest.raises(TokenCipherError):
        TokenCipher.from_base64(a_key()).decrypt(sealed)


def test_when_the_key_is_not_32_bytes_then_the_cipher_refuses_it():
    with pytest.raises(TokenCipherError):
        TokenCipher.from_base64(base64.b64encode(b"short").decode())
