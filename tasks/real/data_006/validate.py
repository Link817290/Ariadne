import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import json

def validate():
    base = os.path.dirname(__file__)
    anomalies_path = os.path.join(base, "anomalies.json")

    if not os.path.exists(anomalies_path):
        return "FAIL: anomalies.json not found"

    with open(anomalies_path) as f:
        try:
            anomalies = json.load(f)
        except json.JSONDecodeError as e:
            return f"FAIL: invalid JSON in anomalies.json: {e}"

    if not isinstance(anomalies, list):
        return "FAIL: anomalies.json should contain a JSON array"

    # Known anomalies in the dataset (0-based indices)
    known_anomalies = {
        12: {"value": 247.83, "type": "spike"},
        34: {"value": 18.05, "type": "drop"},
        55: {"value": None, "type": "null"},
        72: {"value": 289.41, "type": "spike"},
        91: {"value": 3.22, "type": "drop"},
    }

    if len(anomalies) != 5:
        return f"FAIL: expected 5 anomalies, got {len(anomalies)}"

    # Check each anomaly
    found_indices = set()
    for a in anomalies:
        if not isinstance(a, dict):
            return f"FAIL: each anomaly should be an object, got {type(a).__name__}"

        for key in ["index", "type"]:
            if key not in a:
                return f"FAIL: anomaly missing '{key}' field: {a}"

        if "value" not in a:
            return f"FAIL: anomaly missing 'value' field: {a}"

        idx = a["index"]
        if not isinstance(idx, int):
            return f"FAIL: index should be an integer, got {type(idx).__name__}"

        if idx not in known_anomalies:
            return f"FAIL: unexpected anomaly at index {idx}. Expected indices: {sorted(known_anomalies.keys())}"

        expected = known_anomalies[idx]

        # Check type
        if a["type"] != expected["type"]:
            return f"FAIL: index {idx}: expected type '{expected['type']}', got '{a['type']}'"

        # Check value
        if expected["value"] is None:
            if a["value"] is not None:
                return f"FAIL: index {idx}: expected null value, got {a['value']}"
        else:
            if a["value"] is None:
                return f"FAIL: index {idx}: expected value {expected['value']}, got null"
            try:
                if abs(float(a["value"]) - expected["value"]) > 0.1:
                    return f"FAIL: index {idx}: expected value ~{expected['value']}, got {a['value']}"
            except (TypeError, ValueError):
                return f"FAIL: index {idx}: value '{a['value']}' is not a valid number"

        found_indices.add(idx)

    missing = set(known_anomalies.keys()) - found_indices
    if missing:
        return f"FAIL: missing anomalies at indices {sorted(missing)}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
