"""Submitter sign-in and role checks.

Prototype uses salted PBKDF2 hashes and a signed session cookie. In production,
sign-in would be TEA Login (TEAL) or the identity provider TEA selects, with MFA.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets

ITERATIONS = 240_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS).hex()
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
    return hmac.compare_digest(check, digest)


SESSION_SECRET = os.environ.get("BOND_SESSION_SECRET", "local-development-only-change-me")

ROLE_RANK = {"submitter": 1, "tea_reviewer": 2, "tea_admin": 3}


def has_role(user_role: str | None, required: str) -> bool:
    return ROLE_RANK.get(user_role or "", 0) >= ROLE_RANK[required]
