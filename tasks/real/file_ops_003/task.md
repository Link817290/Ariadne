# Task: Organize Files by Extension and Date

## Objective
Organize all files from the `inbox/` directory into a structured `output/` directory based on their file extension and the date embedded in their filename.

## Requirements

### Step 1: Scan the inbox
- Read all files from the `inbox/` directory.
- Identify each file's extension (e.g., `.csv`, `.txt`, `.json`, `.log`, `.py`, `.md`).

### Step 2: Extract dates from filenames
- Look for dates in filenames matching the pattern `YYYY-MM-DD` (e.g., `report_2024-01-15.csv` has date `2024-01`).
- If a filename does not contain a date, classify it as `undated`.

### Step 3: Create output directory structure
- For dated files: `output/{extension}/{YYYY-MM}/{filename}`
  - Example: `inbox/report_2024-01-15.csv` -> `output/csv/2024-01/report_2024-01-15.csv`
  - Example: `inbox/log_2024-03-20.txt` -> `output/txt/2024-03/log_2024-03-20.txt`
- For undated files: `output/{extension}/undated/{filename}`
  - Example: `inbox/todo.txt` -> `output/txt/undated/todo.txt`
- Extension directories should NOT include the dot (use `csv` not `.csv`).

### Step 4: Copy files
- Copy (not move) each file from `inbox/` to its correct output location.
- Preserve file contents exactly.

### Step 5: Create manifest
- Create `output/manifest.json` with this structure:
```json
{
  "total_files": 21,
  "by_extension": {
    "csv": {"count": 4, "files": ["report_2024-01-15.csv", ...]},
    "txt": {"count": 3, "files": [...]},
    ...
  },
  "by_date": {
    "2024-01": {"count": 2, "files": [...]},
    "2024-03": {"count": 2, "files": [...]},
    "undated": {"count": 5, "files": [...]}
  },
  "file_map": {
    "report_2024-01-15.csv": "output/csv/2024-01/report_2024-01-15.csv",
    "todo.txt": "output/txt/undated/todo.txt",
    ...
  }
}
```

### Step 6: Verify completeness
- Ensure every file in `inbox/` appears exactly once in the output structure.
- Ensure manifest `total_files` matches actual file count.

## Constraints
- Pure Python 3.10+, no external dependencies.
- Do not modify original files in `inbox/`.
- Handle edge cases: files with multiple dots in the name, etc.
