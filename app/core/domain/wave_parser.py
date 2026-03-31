"""
Wave number parsing utility for ChipTimer.
Handles both numeric ("1", "2") and English ordinal/cardinal text 
("One", "Two", "First", "Second", etc.) wave column values.
"""

from typing import Optional

# Maps English text representations to integer wave numbers.
# Keys must be lowercase. Extend as needed for other languages.
_WORD_TO_INT: dict[str, int] = {
    # Cardinals
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
    # Ordinals
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    # Common abbreviations / shorthand
    "wave1": 1, "wave2": 2, "wave3": 3, "wave4": 4, "wave5": 5,
    "wave6": 6, "wave7": 7, "wave8": 8, "wave9": 9, "wave10": 10,
    "w1": 1, "w2": 2, "w3": 3, "w4": 4, "w5": 5,
    "w6": 6, "w7": 7, "w8": 8, "w9": 9, "w10": 10,
}


def parse_wave_nr(raw: str) -> Optional[int]:
    """
    Parse a wave column value to an integer wave number.

    Handles:
      - Empty / None → None
      - Pure integer strings: "1", "2", "3" → 1, 2, 3
      - Numeric floats from spreadsheets: "1.0", "2.0" → 1, 2
      - English text (case-insensitive): "One" → 1, "Two" → 2
      - Ordinals (case-insensitive): "First" → 1, "Second" → 2
      - "Wave 1", "Wave 2" (with space): strips "wave " prefix → int
      - Anything else → None (caller logs a warning)

    Returns:
        int if parseable, None otherwise.
    """
    if raw is None:
        return None
    value = str(raw).strip()
    if not value:
        return None

    # 1. Direct integer
    try:
        return int(value)
    except ValueError:
        pass

    # 2. Float from spreadsheet export (e.g. "1.0")
    try:
        f = float(value)
        if f == int(f):
            return int(f)
    except ValueError:
        pass

    # 3. Lowercase lookup (handles "One", "Two", "Wave 1", "w2", etc.)
    normalised = value.lower().replace(" ", "").replace("_", "").replace("-", "")
    # Also try with "wave" prefix stripped
    stripped = normalised.lstrip("wave")
    for candidate in (normalised, stripped):
        result = _WORD_TO_INT.get(candidate)
        if result is not None:
            return result

    return None  # caller should log a warning
