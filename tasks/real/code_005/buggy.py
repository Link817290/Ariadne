"""Text processing utilities: word frequency, search, and formatting.

BUG: Multiple bugs. Fix so validate.py passes.
"""


def word_frequency(text: str) -> dict[str, int]:
    """Count word frequencies, case-insensitive, strip punctuation."""
    words = text.lower().split()
    freq = {}
    for word in words:
        clean = word.strip(".,!?;:'\"()[]")
        freq[clean] = freq.get(clean, 0) + 1
    return freq


def top_n_words(text: str, n: int) -> list[tuple[str, int]]:
    """Return top N most frequent words as [(word, count), ...]."""
    freq = word_frequency(text)
    sorted_words = sorted(freq.items(), key=lambda x: x[1])  # BUG: should be reverse=True
    return sorted_words[:n]


def find_all(text: str, pattern: str) -> list[int]:
    """Find all start positions of pattern in text (case-insensitive)."""
    positions = []
    text_lower = text.lower()
    pattern_lower = pattern.lower()
    start = 0
    while start < len(text_lower):
        pos = text_lower.find(pattern_lower, start)
        if pos == -1:
            break
        positions.append(pos)
        start = pos + len(pattern_lower)  # BUG: should be pos + 1 to find overlapping matches
    return positions


def wrap_text(text: str, width: int) -> str:
    """Wrap text to specified width, breaking at word boundaries."""
    words = text.split()
    lines = []
    current_line = []
    current_len = 0

    for word in words:
        if current_len + len(word) + len(current_line) > width and current_line:
            lines.append(" ".join(current_line))
            current_line = [word]
            current_len = len(word)
        else:
            current_line.append(word)
            current_len += len(word)

    if current_line:
        lines.append(" ".join(current_line))

    return "\n".join(lines)


def truncate(text: str, max_len: int, suffix: str = "...") -> str:
    """Truncate text to max_len, adding suffix if truncated."""
    if len(text) <= max_len:
        return text
    return text[:max_len] + suffix  # BUG: should be text[:max_len - len(suffix)] + suffix
