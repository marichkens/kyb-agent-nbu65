"""EDRPOU (ЄДРПОУ) code checksum.

8 digits; weights depend on the code range. If the weighted sum mod 11 is 10,
the weights are shifted by +2 and the sum recomputed; a second 10 maps to 0.
"""

from __future__ import annotations

_W_LOW = (1, 2, 3, 4, 5, 6, 7)
_W_MID = (7, 1, 2, 3, 4, 5, 6)


def _weights(code: int) -> tuple[int, ...]:
    return _W_MID if 30_000_000 <= code <= 60_000_000 else _W_LOW


def check_digit(first7: str) -> int:
    code = int(first7 + "0")
    w = _weights(code)
    digits = [int(c) for c in first7]
    r = sum(d * k for d, k in zip(digits, w)) % 11
    if r == 10:
        r = sum(d * (k + 2) for d, k in zip(digits, w)) % 11
        if r == 10:
            r = 0
    return r


def is_valid(code: str | None) -> bool:
    if not code or len(code) != 8 or not code.isdigit():
        return False
    return check_digit(code[:7]) == int(code[7])


def make_valid(first7: str) -> str:
    """Complete a 7-digit prefix with its check digit (used by the sample generator)."""
    return first7 + str(check_digit(first7))
