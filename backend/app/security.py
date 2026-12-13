"""Hash kredensial.

Kredensial perangkat berupa token acak 32 byte, sehingga SHA-256 cukup dan murah
diverifikasi pada setiap permintaan. Kata sandi pengguna (rendah entropi) memakai scrypt.
"""
import hashlib
import hmac
import os
import secrets


def new_device_credential() -> str:
    return secrets.token_urlsafe(32)


def new_token() -> str:
    """Token sesi pengguna: acak, buram, 32 byte."""
    return secrets.token_urlsafe(32)


def hash_credential(credential: str) -> str:
    return hashlib.sha256(credential.encode()).hexdigest()


def verify_credential(credential: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_credential(credential), stored_hash)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$%s$%s" % (salt.hex(), digest.hex())


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(digest.hex(), digest_hex)
