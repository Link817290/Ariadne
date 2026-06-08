"""URL validation module with a buggy regex."""

import re
from typing import Optional, Dict


# BUG: This pattern fails to match URLs that have query parameters (?key=value)
# or fragment identifiers (#section). It also fails on URLs with port numbers
# and URLs with paths containing special characters like hyphens.
URL_PATTERN = re.compile(
    r'^(https?://)([a-zA-Z0-9]+\.[a-zA-Z0-9.]+)(/[a-zA-Z0-9/]*)?$'
)


def is_valid_url(url: str) -> bool:
    """Check if the given string is a valid HTTP/HTTPS URL.

    A valid URL must:
    - Start with http:// or https://
    - Have a valid domain (letters, digits, dots, hyphens)
    - Optionally have a path (with hyphens, underscores, dots allowed)
    - Optionally have query parameters (?key=value&key2=value2)
    - Optionally have a fragment (#section)
    - Optionally have a port number (:8080)
    """
    if not isinstance(url, str):
        return False
    return bool(URL_PATTERN.match(url))


def parse_url(url: str) -> Optional[Dict[str, str]]:
    """Parse a URL into its component parts.

    Returns None if the URL is invalid.
    Returns a dict with keys: scheme, domain, port, path, query, fragment
    """
    if not is_valid_url(url):
        return None

    result = {"scheme": "", "domain": "", "port": "", "path": "", "query": "", "fragment": ""}

    # Extract scheme
    if url.startswith("https://"):
        result["scheme"] = "https"
        remainder = url[8:]
    else:
        result["scheme"] = "http"
        remainder = url[7:]

    # Extract fragment
    if "#" in remainder:
        remainder, result["fragment"] = remainder.split("#", 1)

    # Extract query
    if "?" in remainder:
        remainder, result["query"] = remainder.split("?", 1)

    # Extract path
    if "/" in remainder:
        idx = remainder.index("/")
        result["path"] = remainder[idx:]
        remainder = remainder[:idx]
    else:
        result["path"] = "/"

    # Extract port
    if ":" in remainder:
        host, port = remainder.rsplit(":", 1)
        result["domain"] = host
        result["port"] = port
    else:
        result["domain"] = remainder

    return result


def validate_urls(urls: list) -> Dict[str, bool]:
    """Validate a list of URLs and return a mapping of url -> is_valid."""
    return {url: is_valid_url(url) for url in urls}
