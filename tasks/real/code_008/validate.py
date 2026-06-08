import sys, os; sys.path.insert(0, os.path.dirname(__file__))

"""Validation script for code_008: Add error handling."""

import json
import tempfile
import traceback


def reload_processor():
    """Force reimport of processor module."""
    if "processor" in sys.modules:
        del sys.modules["processor"]
    import processor
    return processor


def check_parse_json_file_valid():
    """Test parse_json_file with valid input."""
    try:
        processor = reload_processor()

        # Create a valid JSON file
        data = {"name": "test", "value": 42, "nested": {"a": 1}}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(data, f)
            tmppath = f.name

        try:
            result = processor.parse_json_file(tmppath)
            if result != data:
                return False, f"Valid JSON: got {result}, expected {data}"
            return True, "parse_json_file works with valid input"
        finally:
            os.unlink(tmppath)
    except Exception as e:
        return False, f"Unexpected error: {e}\n{traceback.format_exc()}"


def check_parse_json_file_errors():
    """Test parse_json_file with various bad inputs."""
    try:
        processor = reload_processor()

        # File not found
        result = processor.parse_json_file("/nonexistent/path/file.json")
        if result != {}:
            return False, f"Missing file: got {result!r}, expected {{}}"

        # Invalid JSON
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{invalid json content!!!}")
            tmppath = f.name
        try:
            result = processor.parse_json_file(tmppath)
            if result != {}:
                return False, f"Invalid JSON: got {result!r}, expected {{}}"
        finally:
            os.unlink(tmppath)

        # JSON array instead of object
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump([1, 2, 3], f)
            tmppath = f.name
        try:
            result = processor.parse_json_file(tmppath)
            if not isinstance(result, dict):
                return False, f"JSON array: got {type(result).__name__}, expected dict"
        finally:
            os.unlink(tmppath)

        # JSON scalar
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write('"just a string"')
            tmppath = f.name
        try:
            result = processor.parse_json_file(tmppath)
            if not isinstance(result, dict):
                return False, f"JSON scalar: got {type(result).__name__}, expected dict"
        finally:
            os.unlink(tmppath)

        return True, "parse_json_file handles all error cases"
    except Exception as e:
        return False, f"parse_json_file raised an exception: {e}\n{traceback.format_exc()}"


def check_fetch_url_data_errors():
    """Test fetch_url_data with invalid URLs."""
    try:
        processor = reload_processor()

        # Invalid URL
        result = processor.fetch_url_data("not_a_url")
        if not isinstance(result, tuple) or len(result) != 2:
            return False, f"Invalid URL: got {result!r}, expected tuple of (int, str)"
        status, body = result
        if not isinstance(status, int) or not isinstance(body, str):
            return False, f"Invalid URL: types are ({type(status).__name__}, {type(body).__name__}), expected (int, str)"

        # Unreachable host (use a timeout to keep it fast)
        result = processor.fetch_url_data("http://192.0.2.1/test", timeout=1)
        status, body = result
        if body != "":
            return False, f"Unreachable: body should be empty, got {body!r}"

        # Invalid scheme
        result = processor.fetch_url_data("ftp://invalid.example.com/file")
        status, body = result
        if not isinstance(status, int):
            return False, f"Invalid scheme: status should be int, got {type(status).__name__}"

        return True, "fetch_url_data handles error cases gracefully"
    except Exception as e:
        return False, f"fetch_url_data raised: {e}\n{traceback.format_exc()}"


def check_divide_values_valid():
    """Test divide_values with valid input."""
    try:
        processor = reload_processor()

        result = processor.divide_values(10, 3, 2)
        if result != 3.33:
            return False, f"10/3 rounded to 2: got {result}, expected 3.33"

        result = processor.divide_values(1, 4, 4)
        if result != 0.25:
            return False, f"1/4 rounded to 4: got {result}, expected 0.25"

        result = processor.divide_values(-7.5, 2.5)
        if result != -3.0:
            return False, f"-7.5/2.5: got {result}, expected -3.0"

        return True, "divide_values works with valid inputs"
    except Exception as e:
        return False, f"Unexpected error: {e}\n{traceback.format_exc()}"


def check_divide_values_errors():
    """Test divide_values with bad inputs."""
    try:
        processor = reload_processor()

        # Division by zero
        result = processor.divide_values(10, 0)
        if result is not None:
            return False, f"Division by zero: got {result!r}, expected None"

        # String inputs
        result = processor.divide_values("abc", 5)
        if result is not None:
            return False, f"String numerator: got {result!r}, expected None"

        result = processor.divide_values(10, "xyz")
        if result is not None:
            return False, f"String denominator: got {result!r}, expected None"

        # None inputs
        result = processor.divide_values(None, 5)
        if result is not None:
            return False, f"None numerator: got {result!r}, expected None"

        return True, "divide_values handles all error cases"
    except Exception as e:
        return False, f"divide_values raised: {e}\n{traceback.format_exc()}"


def check_convert_types_valid():
    """Test convert_types with valid inputs."""
    try:
        processor = reload_processor()

        # Int conversion
        result = processor.convert_types(["1", "2", "3"], "int")
        if result != [1, 2, 3]:
            return False, f"Int conversion: got {result}, expected [1, 2, 3]"

        # Float conversion
        result = processor.convert_types(["1.5", "2.7"], "float")
        if result != [1.5, 2.7]:
            return False, f"Float conversion: got {result}, expected [1.5, 2.7]"

        # Bool conversion
        result = processor.convert_types(["true", "false", "1", "0", "yes", "no"], "bool")
        if result != [True, False, True, False, True, False]:
            return False, f"Bool conversion: got {result}, expected [True, False, True, False, True, False]"

        # Upper conversion
        result = processor.convert_types(["hello", "world"], "upper")
        if result != ["HELLO", "WORLD"]:
            return False, f"Upper conversion: got {result}, expected ['HELLO', 'WORLD']"

        return True, "convert_types works with valid inputs"
    except Exception as e:
        return False, f"Unexpected error: {e}\n{traceback.format_exc()}"


def check_convert_types_errors():
    """Test convert_types with bad inputs."""
    try:
        processor = reload_processor()

        # Invalid target type
        result = processor.convert_types(["1", "2"], "invalid_type")
        if result != []:
            return False, f"Invalid type: got {result!r}, expected []"

        # Non-list input
        result = processor.convert_types("not a list", "int")
        if result != []:
            return False, f"Non-list input: got {result!r}, expected []"

        # None input
        result = processor.convert_types(None, "int")
        if result != []:
            return False, f"None input: got {result!r}, expected []"

        # Partial failures — some values can't convert to int
        result = processor.convert_types(["1", "abc", "3", "def", "5"], "int")
        if result != [1, 3, 5]:
            return False, f"Partial int failures: got {result}, expected [1, 3, 5]"

        # None values in list should be skipped
        result = processor.convert_types(["1", None, "3"], "int")
        if result != [1, 3]:
            return False, f"None in list: got {result}, expected [1, 3]"

        # Partial float failures
        result = processor.convert_types(["1.5", "bad", "3.0"], "float")
        if result != [1.5, 3.0]:
            return False, f"Partial float failures: got {result}, expected [1.5, 3.0]"

        return True, "convert_types handles all error cases"
    except Exception as e:
        return False, f"convert_types raised: {e}\n{traceback.format_exc()}"


def main():
    checks = [
        ("parse_json_file valid input", check_parse_json_file_valid),
        ("parse_json_file error handling", check_parse_json_file_errors),
        ("fetch_url_data error handling", check_fetch_url_data_errors),
        ("divide_values valid input", check_divide_values_valid),
        ("divide_values error handling", check_divide_values_errors),
        ("convert_types valid input", check_convert_types_valid),
        ("convert_types error handling", check_convert_types_errors),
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
