# Task: Nested JSON Flatten + Schema Validation

## Objective
Flatten a deeply nested JSON structure (company -> departments -> employees) into a flat CSV file with one row per employee, then validate the output against a provided schema definition.

## Input Files

- **nested.json** - 3-level nested JSON: companies (3) -> departments (2-3 each) -> employees (2-4 each), totaling 20 employees
- **schema.json** - Schema definition specifying column names, types, constraints, sort order, and uniqueness requirements

## Steps

1. Read `nested.json` and parse the nested structure.
2. Read `schema.json` and understand the expected output format.
3. Traverse the nested structure: for each company, for each department, for each employee, create one flat record.
4. Denormalize company-level fields into each employee row: `company_name`, `company_founded` (from `founded`), `company_hq_country` (from `hq_country`).
5. Denormalize department-level fields: `dept_name`, `dept_budget` (from `budget`).
6. Include all employee-level fields: `emp_id`, `first_name`, `last_name`, `role`, `salary`, `hire_date`.
7. Validate that `emp_id` matches the pattern `^E\d{3}$`.
8. Validate that `salary` and `dept_budget` are non-negative integers.
9. Validate that `company_founded` is between 1900 and 2030.
10. Validate that `hire_date` is a valid date in YYYY-MM-DD format.
11. Ensure all `emp_id` values are unique (as specified in schema constraints).
12. Sort the output by `emp_id` ascending.
13. Write to `flat.csv` with columns in the exact order specified in the schema.
14. Verify the total row count matches the schema constraint (20 rows).
15. Run `validate.py` to confirm correctness.

## Expected Output
`flat.csv` with exactly 20 rows (one per employee), sorted by emp_id, with 11 columns matching the schema definition.

## Constraints
- Pure Python only (no pandas, no external libraries)
- Column order must match the schema definition exactly
- All schema validations must pass
