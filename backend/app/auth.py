import hashlib
import hmac
import os

from . import db


# ============================================================
# PASSWORD HASHING
# ============================================================

def hash_password(password: str) -> str:
    """
    PBKDF2 password hashing suitable for this local demo.
    """

    if not password:
        raise ValueError("Password cannot be empty.")

    salt = os.urandom(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        120_000,
    )

    return (
        salt.hex()
        + ":"
        + password_hash.hex()
    )


def verify_password(
    password: str,
    stored_hash: str,
) -> bool:

    try:

        salt_hex, hash_hex = stored_hash.split(
            ":",
            1,
        )

        salt = bytes.fromhex(
            salt_hex
        )

        expected_hash = bytes.fromhex(
            hash_hex
        )

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            120_000,
        )

        return hmac.compare_digest(
            actual_hash,
            expected_hash,
        )

    except Exception:

        return False


# ============================================================
# REGISTER
# ============================================================

def register_user(
    username: str,
    password: str,
    role: str = "USER",
) -> dict:

    username = username.strip()

    if not username:
        raise ValueError(
            "Username is required."
        )

    if len(password) < 6:
        raise ValueError(
            "Password must contain at least 6 characters."
        )

    role = role.upper()

    if role not in {
        "USER",
        "SUPPORT",
        "ADMIN",
    }:
        raise ValueError(
            "Invalid role."
        )

    existing = db.get_user_by_username(
        username
    )

    if existing:
        raise ValueError(
            "Username already exists."
        )

    password_hash = hash_password(
        password
    )

    user_id = db.create_user(
        username=username,
        password_hash=password_hash,
        role=role,
    )

    return {
        "id": user_id,
        "username": username,
        "role": role,
    }


# ============================================================
# LOGIN
# ============================================================

def login_user(
    username: str,
    password: str,
) -> dict | None:

    user = db.get_user_by_username(
        username.strip()
    )

    if not user:
        return None

    if not bool(
        user.get(
            "is_active",
            1,
        )
    ):
        return None

    if not verify_password(
        password,
        user["password_hash"],
    ):
        return None

    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
    }