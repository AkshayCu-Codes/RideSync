import string

from app.core.security import access_token_matches, generate_access_token, hash_access_token

URL_SAFE_CHARACTERS = set(string.ascii_letters + string.digits + "-_")


def test_generated_access_tokens_are_unique_and_url_safe() -> None:
    tokens = {generate_access_token() for _ in range(100)}

    assert len(tokens) == 100
    assert all(len(token) >= 43 for token in tokens)
    assert all(set(token) <= URL_SAFE_CHARACTERS for token in tokens)


def test_access_token_matches_only_its_own_hash() -> None:
    token = generate_access_token()
    token_hash = hash_access_token(token)

    assert len(token_hash) == 64
    assert access_token_matches(token, token_hash)
    assert not access_token_matches(generate_access_token(), token_hash)


def test_missing_or_backfilled_hashes_never_match() -> None:
    token = generate_access_token()

    assert not access_token_matches(token, None)
    assert not access_token_matches(token, "")
