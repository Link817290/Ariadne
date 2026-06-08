"""Validator for code_005: Text processing utilities."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from buggy import word_frequency, top_n_words, find_all, wrap_text, truncate

def validate():
    errors = []

    # word_frequency
    freq = word_frequency("Hello hello HELLO world")
    if freq.get("hello") != 3:
        errors.append(f"'hello' freq should be 3, got {freq.get('hello')}")
    if freq.get("world") != 1:
        errors.append(f"'world' freq should be 1, got {freq.get('world')}")

    # top_n_words: should return highest frequency first
    text = "the cat sat on the mat the cat"
    top = top_n_words(text, 2)
    if top[0][0] != "the" or top[0][1] != 3:
        errors.append(f"top word should be ('the', 3), got {top[0]}")
    if top[1][0] != "cat" or top[1][1] != 2:
        errors.append(f"second word should be ('cat', 2), got {top[1]}")

    # find_all: overlapping matches
    positions = find_all("aaa", "aa")
    if positions != [0, 1]:
        errors.append(f"find_all('aaa','aa') should be [0,1], got {positions}")

    # find_all: case insensitive
    positions = find_all("Hello hello HELLO", "hello")
    if positions != [0, 6, 12]:
        errors.append(f"find_all case insensitive should be [0,6,12], got {positions}")

    # wrap_text
    wrapped = wrap_text("one two three four five", 10)
    lines = wrapped.split("\n")
    for line in lines:
        if len(line) > 10:
            errors.append(f"wrap_text line too long: '{line}' ({len(line)} > 10)")

    # truncate: total length should be max_len
    r = truncate("Hello, World!", 8)
    if len(r) != 8:
        errors.append(f"truncate len should be 8, got {len(r)} ('{r}')")
    if not r.endswith("..."):
        errors.append(f"truncate should end with '...', got '{r}'")
    if r != "Hello...":
        errors.append(f"truncate should be 'Hello...', got '{r}'")

    # truncate: no truncation needed
    r = truncate("Hi", 10)
    if r != "Hi":
        errors.append(f"truncate short text should be 'Hi', got '{r}'")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
