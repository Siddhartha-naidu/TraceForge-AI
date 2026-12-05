"""Batch event stream processor with a subtle loop-advancement bug."""

from typing import List


def collect_valid_events(events: List[int]) -> List[int]:
    """Return all non-negative event IDs in order, skipping negative sentinel values."""
    valid: List[int] = []
    idx = 0
    while idx < len(events):
        value = events[idx]
        if value < 0:
            # BUG 4: Missing `idx += 1` before `continue` causes an infinite loop
            # whenever a negative sentinel value is encountered.
            continue
        valid.append(value)
        idx += 1
    return valid
