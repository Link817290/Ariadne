"""CSV parser that reads a CSV file and returns summary statistics.

BUG: There are multiple bugs in this file. Fix them all so validate.py passes.
"""

import csv
from pathlib import Path


def parse_csv(filepath: str) -> dict:
    """Parse CSV and return stats: row_count, column_names, numeric_means."""
    result = {
        "row_count": 0,
        "column_names": [],
        "numeric_means": {},
    }

    with open(filepath, "r") as f:
        reader = csv.DictReader(f)
        result["column_names"] = reader.fieldnames

        rows = list(reader)
        result["row_count"] = len(rows) + 1  # BUG: off-by-one

        # Calculate means for numeric columns
        for col in reader.fieldnames:
            values = []
            for row in rows:
                try:
                    values.append(float(row[col]))
                except (ValueError, TypeError):
                    pass
            if values:
                result["numeric_means"][col] = sum(values) / len(rows)  # BUG: should divide by len(values)

    return result


def filter_rows(filepath: str, column: str, min_value: float) -> list[dict]:
    """Return rows where column value >= min_value."""
    filtered = []
    with open(filepath, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if float(row[column]) > min_value:  # BUG: should be >= not >
                filtered.append(row)
    return filtered


def write_summary(stats: dict, output_path: str):
    """Write summary stats to a text file."""
    with open(output_path, "w") as f:
        f.write(f"Row count: {stats['row_count']}\n")
        f.write(f"Columns: {', '.join(stats['column_names'])}\n")
        for col, mean in stats["numeric_means"].items():
            f.write(f"Mean of {col}: {mean:.2f}\n")
