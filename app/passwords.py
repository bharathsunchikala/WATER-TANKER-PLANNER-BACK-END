"""Passwords and login cookies, with Python's own tools (SPEC.md, S7)."""

import hashlib
import hmac
import secrets


def hash_password(password, salt=None):
    """A one-way code. The random salt makes the same password look different each time."""
    salt = salt or secrets.token_bytes(16)
    code = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)
    return f"{salt.hex()}:{code.hex()}"


def password_is_right(password, stored):
    """Takes equally long when the login does not exist, so nobody can find out which logins exist."""
    salt = bytes.fromhex(stored.split(":")[0]) if stored else b"no such login"
    return hmac.compare_digest(hash_password(password, salt), stored or "")


def new_cookie():
    return secrets.token_urlsafe(32)


def hash_cookie(cookie):
    """The cookie is long and random, so a fast hash is enough."""
    return hashlib.sha256(cookie.encode()).hexdigest()
