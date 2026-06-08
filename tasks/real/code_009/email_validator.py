"""Email validation module with a buggy regex."""

import re
from typing import List, Tuple


# BUG: This pattern is too loose.
# It accepts emails without a domain part after @, like "user@"
# It also accepts emails with consecutive dots in domain like "user@test..com"
# It also accepts emails starting with a dot like ".user@example.com"
EMAIL_PATTERN = re.compile(
    r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]*$'
)


def is_valid_email(email: str) -> bool:
    """Check if the given string is a valid email address.

    A valid email must:
    - Have a local part (before @) that doesn't start or end with a dot
    - Have exactly one @ symbol
    - Have a domain with at least one dot
    - Have a TLD of at least 2 characters
    - Not have consecutive dots in the domain
    """
    if not isinstance(email, str):
        return False
    return bool(EMAIL_PATTERN.match(email))


def extract_emails(text: str) -> List[str]:
    """Extract all valid email addresses from a block of text."""
    # Uses a slightly different pattern for findall (no anchors)
    candidates = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]*', text)
    return [c for c in candidates if is_valid_email(c)]


def validate_email_list(emails: List[str]) -> List[Tuple[str, bool]]:
    """Validate a list of emails and return tuples of (email, is_valid)."""
    return [(email, is_valid_email(email)) for email in emails]
