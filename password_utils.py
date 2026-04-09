"""
password_utils.py
─────────────────
Bcrypt password hashing and verification utility.

Install dependency:
    pip install bcrypt

Usage:
    from password_utils import hash_password, verify_password
"""

import bcrypt


# ─────────────────────────────────────────────────────────────────────────────
# Hashing
# ─────────────────────────────────────────────────────────────────────────────

def hash_password(plain_password: str, rounds: int = 12) -> str:
    """
    Hash a plain-text password using bcrypt.

    Args:
        plain_password: The raw password string from the user.
        rounds:         Cost factor (work factor). Higher = slower = more secure.
                        12 is a sensible production default (2^12 iterations).
                        Range: 4 (fastest, testing only) – 31 (extremely slow).

    Returns:
        A bcrypt hash string (60 characters), safe to store directly in the DB.

    Example:
        >>> hashed = hash_password("hunter2")
        >>> print(hashed)
        '$2b$12$e0NnC1a4Uu0Y8Id3W...'
    """
    password_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=rounds)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


# ─────────────────────────────────────────────────────────────────────────────
# Verification
# ─────────────────────────────────────────────────────────────────────────────

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain-text password against a stored bcrypt hash.

    Args:
        plain_password:   The raw password string provided by the user at login.
        hashed_password:  The bcrypt hash string retrieved from the database.

    Returns:
        True if the password matches, False otherwise.

    Example:
        >>> verify_password("hunter2", hashed)
        True
        >>> verify_password("wrongpass", hashed)
        False
    """
    password_bytes = plain_password.encode("utf-8")
    hashed_bytes = hashed_password.encode("utf-8")
    return bcrypt.checkpw(password_bytes, hashed_bytes)


# ─────────────────────────────────────────────────────────────────────────────
# Optional: re-hash if cost factor is outdated
# ─────────────────────────────────────────────────────────────────────────────

# def needs_rehash(hashed_password: str, target_rounds: int = 12) -> bool:
#     """
#     Check whether a stored hash was made with fewer rounds than the current
#     target. Call this after a successful login and re-hash if True.

#     Args:
#         hashed_password: The bcrypt hash string from the database.
#         target_rounds:   The minimum acceptable cost factor.

#     Returns:
#         True if the hash should be upgraded, False if it is current.
#     """
#     current_rounds = bcrypt.rounds(hashed_password.encode("utf-8"))
#     return current_rounds < target_rounds


# ─────────────────────────────────────────────────────────────────────────────
# Example usage
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    raw = "dhanushsecret"

    # 1. Hash on registration
    stored_hash = hash_password(raw, rounds=12)
    print(f"Stored hash : {stored_hash}")

    # 2. Verify on login
    print(f"Correct pw  : {verify_password(raw, stored_hash)}")       # True
    print(f"Wrong pw    : {verify_password('wrong', stored_hash)}")    # False

    # 3. Check if rehash needed (e.g. after upgrading cost factor)
    # print(f"Needs rehash: {needs_rehash(stored_hash, target_rounds=14)}")