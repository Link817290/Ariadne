import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import csv
import json
import re
from datetime import datetime

def validate():
    base = os.path.dirname(__file__)
    flat_path = os.path.join(base, "flat.csv")
    schema_path = os.path.join(base, "schema.json")
    nested_path = os.path.join(base, "nested.json")

    if not os.path.exists(flat_path):
        return "FAIL: flat.csv not found"

    # Load schema
    with open(schema_path) as f:
        schema = json.load(f)

    # Load nested source for value verification
    with open(nested_path) as f:
        source = json.load(f)

    # Build expected records from source
    expected = []
    for company in source["companies"]:
        for dept in company["departments"]:
            for emp in dept["employees"]:
                expected.append({
                    "emp_id": emp["emp_id"],
                    "first_name": emp["first_name"],
                    "last_name": emp["last_name"],
                    "role": emp["role"],
                    "salary": str(emp["salary"]),
                    "hire_date": emp["hire_date"],
                    "dept_name": dept["dept_name"],
                    "dept_budget": str(dept["budget"]),
                    "company_name": company["company_name"],
                    "company_founded": str(company["founded"]),
                    "company_hq_country": company["hq_country"],
                })
    expected.sort(key=lambda r: r["emp_id"])

    # Read flat.csv
    with open(flat_path, newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
        rows = list(reader)

    # Check headers match schema column order
    expected_headers = [col["name"] for col in schema["columns"]]
    if headers != expected_headers:
        return f"FAIL: headers mismatch. Got {headers}, expected {expected_headers}"

    # Check row count
    total_expected = schema["constraints"]["total_rows"]
    if len(rows) != total_expected:
        return f"FAIL: expected {total_expected} rows, got {len(rows)}"

    # Check sorted by emp_id
    emp_ids = [r["emp_id"] for r in rows]
    if emp_ids != sorted(emp_ids):
        return "FAIL: rows not sorted by emp_id"

    # Check uniqueness
    if len(set(emp_ids)) != len(emp_ids):
        return "FAIL: emp_id values are not unique"

    # Validate each row against schema and expected values
    for i, row in enumerate(rows):
        exp = expected[i]

        # Check emp_id pattern
        if not re.match(r"^E\d{3}$", row["emp_id"]):
            return f"FAIL: row {i}: emp_id '{row['emp_id']}' does not match pattern"

        # Check date format
        try:
            datetime.strptime(row["hire_date"], "%Y-%m-%d")
        except ValueError:
            return f"FAIL: row {i}: invalid hire_date '{row['hire_date']}'"

        # Check integer fields
        for field in ["salary", "dept_budget"]:
            try:
                val = int(row[field])
                if val < 0:
                    return f"FAIL: row {i}: {field} is negative"
            except ValueError:
                return f"FAIL: row {i}: {field} '{row[field]}' is not an integer"

        # Check founded range
        try:
            founded = int(row["company_founded"])
            if not (1900 <= founded <= 2030):
                return f"FAIL: row {i}: company_founded {founded} out of range"
        except ValueError:
            return f"FAIL: row {i}: company_founded '{row['company_founded']}' is not an integer"

        # Check values match source
        for key in exp:
            if row[key].strip() != exp[key]:
                return f"FAIL: row {i}: field '{key}' got '{row[key].strip()}', expected '{exp[key]}'"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
