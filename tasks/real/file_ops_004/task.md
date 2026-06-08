# Task: Deduplicate Files Across Three Directories

## Objective
Find and report duplicate files across `dir_a/`, `dir_b/`, and `dir_c/` based on content hash, keeping only the first occurrence.

## Requirements

### Step 1: Scan all three directories
- Read all files from `dir_a/`, `dir_b/`, and `dir_c/`.
- Compute the SHA-256 hash of each file's content.

### Step 2: Identify duplicates
- Group files by their content hash.
- Files with the same hash are duplicates regardless of filename.
- The "first occurrence" is determined by directory priority: `dir_a` > `dir_b` > `dir_c`, then alphabetical by filename within a directory.

### Step 3: Create unique output
- Create `output/` directory containing only unique files (one per hash).
- Copy the first occurrence of each unique file into `output/`.
- Keep the original filename from the first occurrence.

### Step 4: Generate dedup_report.json
- Create `dedup_report.json` in the task root with this structure:
```json
{
  "total_files_scanned": 15,
  "unique_files": 10,
  "duplicate_groups": [
    {
      "hash": "sha256_hex_string",
      "kept": {"dir": "dir_a", "filename": "report.txt"},
      "duplicates": [
        {"dir": "dir_b", "filename": "quarterly_report.txt"},
      ]
    }
  ],
  "space_saved_bytes": 1234,
  "unique_file_list": ["report.txt", "config.json", ...]
}
```

### Step 5: Verify
- Every unique content hash should appear exactly once in `output/`.
- All duplicates should be accounted for in the report.
- `space_saved_bytes` should be the total size of removed duplicate files.

## Constraints
- Pure Python 3.10+, no external dependencies.
- Do not modify original directories.
- Use SHA-256 for content hashing.
