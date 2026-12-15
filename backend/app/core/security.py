"""Trip access tokens (D-007: anonymous-first).

Creating a trip returns a random secret token once. We store only its SHA-256 hash, so a
database leak doesn't hand out access. A fast hash is fine here because the token is 32
random bytes, impossible to guess; slow hashes (bcrypt, argon2) exist for human passwords,
which are guessable. Comparisons use hmac.compare_digest, which takes the same time
whether the first or the last character differs (no timing hints for an attacker).
"""

import hashlib
import hmac
import secrets

ACCESS_TOKEN_BYTES = 32  # ~43 URL-safe characters
SHARE_TOKEN_BYTES = 16
MAX_TOKEN_LENGTH = 100  # longer header values are rejected without hashing them


def new_access_token() -> str:
    return secrets.token_urlsafe(ACCESS_TOKEN_BYTES)


def new_share_token() -> str:
    return secrets.token_urlsafe(SHARE_TOKEN_BYTES)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_matches(token: str, stored_hash: str) -> bool:
    if len(token) > MAX_TOKEN_LENGTH:
        return False
    return hmac.compare_digest(hash_token(token), stored_hash)
