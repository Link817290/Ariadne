import sys, os; sys.path.insert(0, os.path.dirname(__file__))

"""Validation script for code_009: Fix regex bugs across 3 files."""

import traceback


def reload_modules():
    """Force reimport of all validator modules."""
    for mod in ["email_validator", "url_validator", "date_parser"]:
        if mod in sys.modules:
            del sys.modules[mod]


def check_email_valid_accepted():
    """Test that valid emails are accepted."""
    reload_modules()
    try:
        from email_validator import is_valid_email

        valid_emails = [
            "user@example.com",
            "test.user@domain.org",
            "alice+tag@sub.domain.co.uk",
            "name123@test-domain.com",
            "a@b.co",
            "user%special@example.museum",
        ]
        for email in valid_emails:
            if not is_valid_email(email):
                return False, f"Rejected valid email: {email!r}"

        return True, "All valid emails accepted"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_email_invalid_rejected():
    """Test that invalid emails are rejected."""
    reload_modules()
    try:
        from email_validator import is_valid_email

        invalid_emails = [
            "user@",              # No domain
            "@example.com",       # No local part
            "user@.com",          # Domain starts with dot
            "user@test..com",     # Consecutive dots in domain
            ".user@example.com",  # Local part starts with dot
            "user.@example.com",  # Local part ends with dot
            "user",               # No @ at all
            "",                   # Empty string
            "user@com",           # No TLD dot
            "user@example.c",     # TLD too short (1 char)
        ]
        for email in invalid_emails:
            if is_valid_email(email):
                return False, f"Accepted invalid email: {email!r}"

        return True, "All invalid emails rejected"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_email_extract():
    """Test email extraction from text."""
    reload_modules()
    try:
        from email_validator import extract_emails

        text = "Contact alice@example.com or bob@ for info. Also try carol@test.org."
        emails = extract_emails(text)

        if "alice@example.com" not in emails:
            return False, f"Failed to extract alice@example.com from text, got {emails}"
        if "carol@test.org" not in emails:
            return False, f"Failed to extract carol@test.org from text, got {emails}"
        if "bob@" in emails:
            return False, f"Incorrectly extracted 'bob@' from text"

        return True, "Email extraction works correctly"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_url_valid_accepted():
    """Test that valid URLs are accepted."""
    reload_modules()
    try:
        from url_validator import is_valid_url

        valid_urls = [
            "http://example.com",
            "https://example.com",
            "https://example.com/path",
            "https://example.com/path/to/page",
            "https://example.com/path?key=value",
            "https://example.com/path?key=value&other=123",
            "https://example.com/page#section",
            "https://example.com/path?q=1#top",
            "http://localhost:8080/api",
            "https://example.com:443/secure",
            "https://example.com/my-page",
            "https://example.com/my_page",
            "https://sub.domain.example.com/path",
        ]
        for url in valid_urls:
            if not is_valid_url(url):
                return False, f"Rejected valid URL: {url!r}"

        return True, "All valid URLs accepted"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_url_invalid_rejected():
    """Test that invalid URLs are rejected."""
    reload_modules()
    try:
        from url_validator import is_valid_url

        invalid_urls = [
            "ftp://example.com",       # Wrong scheme
            "example.com",             # No scheme
            "://example.com",          # No scheme name
            "",                        # Empty
            "http://",                 # No domain
            "not a url at all",        # Random text
        ]
        for url in invalid_urls:
            if is_valid_url(url):
                return False, f"Accepted invalid URL: {url!r}"

        return True, "All invalid URLs rejected"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_url_parse():
    """Test URL parsing returns correct components."""
    reload_modules()
    try:
        from url_validator import parse_url

        result = parse_url("https://example.com:8080/path/to/page?q=search&lang=en#results")
        if result is None:
            return False, "parse_url returned None for valid URL with all components"

        if result["scheme"] != "https":
            return False, f"Scheme: got {result['scheme']!r}, expected 'https'"
        if result["domain"] != "example.com":
            return False, f"Domain: got {result['domain']!r}, expected 'example.com'"
        if result["port"] != "8080":
            return False, f"Port: got {result['port']!r}, expected '8080'"
        if result["query"] != "q=search&lang=en":
            return False, f"Query: got {result['query']!r}, expected 'q=search&lang=en'"
        if result["fragment"] != "results":
            return False, f"Fragment: got {result['fragment']!r}, expected 'results'"

        return True, "URL parsing works correctly"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_date_valid_accepted():
    """Test that valid dates are accepted."""
    reload_modules()
    try:
        from date_parser import parse_date, is_valid_date

        valid_dates = [
            ("2024-01-01", {"year": 2024, "month": 1, "day": 1}),
            ("2024-12-31", {"year": 2024, "month": 12, "day": 31}),
            ("2000-06-15", {"year": 2000, "month": 6, "day": 15}),
            ("1999-02-28", {"year": 1999, "month": 2, "day": 28}),
        ]
        for date_str, expected in valid_dates:
            result = parse_date(date_str)
            if result is None:
                return False, f"Rejected valid date: {date_str!r}"
            if result != expected:
                return False, f"Date {date_str}: got {result}, expected {expected}"

        return True, "All valid dates accepted and parsed correctly"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_date_invalid_rejected():
    """Test that invalid dates are rejected."""
    reload_modules()
    try:
        from date_parser import parse_date, is_valid_date

        invalid_dates = [
            "2024-00-15",   # Month 00
            "2024-13-15",   # Month 13
            "2024-99-15",   # Month 99
            "2024-06-00",   # Day 00
            "2024-06-32",   # Day 32
            "2024-06-99",   # Day 99
            "2024-00-00",   # Both invalid
            "24-01-01",     # 2-digit year
            "not-a-date",   # Garbage
            "",             # Empty
            "2024/01/01",   # Wrong separator
        ]
        for date_str in invalid_dates:
            result = parse_date(date_str)
            if result is not None:
                return False, f"Accepted invalid date: {date_str!r} -> {result}"

        return True, "All invalid dates rejected"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def check_date_find_in_text():
    """Test date extraction from text only finds valid dates."""
    reload_modules()
    try:
        from date_parser import find_dates_in_text

        text = "Events: 2024-01-15 launch, 2024-13-01 invalid, 2024-06-30 deadline, 2024-00-10 bad"
        dates = find_dates_in_text(text)

        if "2024-01-15" not in dates:
            return False, f"Missed valid date 2024-01-15, got {dates}"
        if "2024-06-30" not in dates:
            return False, f"Missed valid date 2024-06-30, got {dates}"
        if "2024-13-01" in dates:
            return False, f"Accepted invalid date 2024-13-01"
        if "2024-00-10" in dates:
            return False, f"Accepted invalid date 2024-00-10"

        return True, "Date extraction from text works correctly"
    except Exception as e:
        return False, f"Error: {e}\n{traceback.format_exc()}"


def main():
    checks = [
        ("Valid emails accepted", check_email_valid_accepted),
        ("Invalid emails rejected", check_email_invalid_rejected),
        ("Email extraction", check_email_extract),
        ("Valid URLs accepted", check_url_valid_accepted),
        ("Invalid URLs rejected", check_url_invalid_rejected),
        ("URL parsing", check_url_parse),
        ("Valid dates accepted", check_date_valid_accepted),
        ("Invalid dates rejected", check_date_invalid_rejected),
        ("Date extraction from text", check_date_find_in_text),
    ]

    all_passed = True
    for name, check_fn in checks:
        passed, msg = check_fn()
        status = "PASS" if passed else "FAIL"
        print(f"{status}: {name} - {msg}")
        if not passed:
            all_passed = False

    if all_passed:
        print("\nPASS")
        sys.exit(0)
    else:
        print("\nFAIL: Not all checks passed")
        sys.exit(1)


if __name__ == "__main__":
    main()
