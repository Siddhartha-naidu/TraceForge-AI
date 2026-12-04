"""Session token validation utilities."""


def is_token_valid(issued_at: int, ttl_seconds: int, current_time: int) -> bool:
    """Determine whether an auth token is still valid at `current_time`.

    A token is valid strictly before its expiration timestamp
    (`issued_at + ttl_seconds`). Once `current_time` reaches or exceeds
    `issued_at + ttl_seconds`, the token is expired and must return False.
    """
    if ttl_seconds < 0:
        raise ValueError("ttl_seconds must be non-negative")
    if current_time < issued_at:
        return False
    expires_at = issued_at + ttl_seconds
    # BUG 3: Off-by-one boundary check (`<=` treats exact expiration timestamp as valid)
    return current_time <= expires_at
