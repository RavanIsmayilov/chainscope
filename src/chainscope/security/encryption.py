import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_SIZE = 12


def encrypt_secret(key_hex: str, plaintext: str) -> bytes:
    key = bytes.fromhex(key_hex)
    aesgcm = AESGCM(key)
    nonce = os.urandom(_NONCE_SIZE)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return nonce + ciphertext


def decrypt_secret(key_hex: str, blob: bytes) -> str:
    key = bytes.fromhex(key_hex)
    aesgcm = AESGCM(key)
    nonce, ciphertext = blob[:_NONCE_SIZE], blob[_NONCE_SIZE:]
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")


def mask_secret(plaintext: str) -> str:
    if len(plaintext) <= 4:
        return "*" * len(plaintext)
    return plaintext[:2] + "*" * (len(plaintext) - 4) + plaintext[-2:]
