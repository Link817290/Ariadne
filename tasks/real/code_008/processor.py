"""Data processing functions that lack proper error handling."""

import json
import urllib.request
import urllib.error
from typing import Any, Dict, List, Optional, Tuple, Union


def parse_json_file(filepath: str) -> Dict[str, Any]:
    """Parse a JSON file and return its contents as a dictionary.

    Currently has no error handling for:
    - File not found
    - Permission errors
    - Invalid JSON syntax
    - File containing a JSON array or scalar instead of object

    Should return an empty dict on any error and NOT raise exceptions.
    """
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    data = json.loads(content)
    return data


def fetch_url_data(url: str, timeout: int = 5) -> Tuple[int, str]:
    """Fetch data from a URL and return (status_code, body).

    Currently has no error handling for:
    - Invalid URL format
    - Connection timeouts
    - HTTP errors (404, 500, etc.)
    - Network unreachable
    - SSL certificate errors

    Should return (0, "") on any error and NOT raise exceptions.
    """
    req = urllib.request.Request(url, headers={"User-Agent": "DataProcessor/1.0"})
    response = urllib.request.urlopen(req, timeout=timeout)
    status = response.getcode()
    body = response.read().decode("utf-8")
    return (status, body)


def divide_values(numerator: Union[int, float], denominator: Union[int, float],
                  precision: int = 2) -> Optional[float]:
    """Divide two values and return the result rounded to the given precision.

    Currently has no error handling for:
    - Division by zero
    - Non-numeric inputs (strings, None, etc.)
    - Overflow with extremely large numbers
    - Invalid precision (negative, non-integer)

    Should return None on any error and NOT raise exceptions.
    """
    result = numerator / denominator
    rounded = round(result, precision)
    return rounded


def convert_types(values: List[str], target_type: str) -> List[Any]:
    """Convert a list of string values to the specified target type.

    Supported target_type values: "int", "float", "bool", "upper", "lower"

    Currently has no error handling for:
    - Invalid target_type not in supported list
    - Values that cannot be converted (e.g., "abc" to int)
    - None values in the list
    - Empty string conversion
    - Non-list input

    Should return an empty list on any error and NOT raise exceptions.
    For partial failures (some values convert, some don't), skip failed
    conversions and return only the successfully converted values.
    """
    converters = {
        "int": int,
        "float": float,
        "bool": lambda x: x.lower() in ("true", "1", "yes"),
        "upper": str.upper,
        "lower": str.lower,
    }
    converter = converters[target_type]
    result = [converter(v) for v in values]
    return result
