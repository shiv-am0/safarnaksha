from app.core.security import (
    MAX_TOKEN_LENGTH,
    hash_token,
    new_access_token,
    new_share_token,
    token_matches,
)


def test_tokens_are_random_and_long_enough() -> None:
    tokens = {new_access_token() for _ in range(100)}

    assert len(tokens) == 100
    assert all(len(token) >= 40 for token in tokens)
    assert len(new_share_token()) >= 20


def test_hash_is_not_the_token_and_matches_only_the_right_token() -> None:
    token = new_access_token()
    stored = hash_token(token)

    assert stored != token
    assert len(stored) == 64  # SHA-256 hex
    assert token_matches(token, stored)
    assert not token_matches(token + "x", stored)
    assert not token_matches(new_access_token(), stored)


def test_overlong_tokens_are_rejected() -> None:
    assert not token_matches("a" * (MAX_TOKEN_LENGTH + 1), hash_token("a" * (MAX_TOKEN_LENGTH + 1)))
