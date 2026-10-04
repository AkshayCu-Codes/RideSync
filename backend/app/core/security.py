import hashlib
import hmac
import secrets

ACCESS_TOKEN_BYTES = 32


def generate_access_token() -> str:
    """Return a new URL-safe bearer token with 256 bits of entropy."""
    return secrets.token_urlsafe(ACCESS_TOKEN_BYTES)


def hash_access_token(token: str) -> str:
    """Return the SHA-256 hex digest stored in place of a bearer token.

    Tokens are high-entropy random values, so a fast unsalted hash is sufficient; a slow
    password hash would only add latency to every authenticated request.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def access_token_matches(token: str, token_hash: str | None) -> bool:
    """Compare a presented token with a stored hash in constant time."""
    if token_hash is None:
        return False
    return hmac.compare_digest(hash_access_token(token), token_hash)
