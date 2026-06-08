# Task: Flatten a 5-Level Nested Directory

## Objective
Flatten all files from the deeply nested `deep/` directory into a single `flat/` directory, handling name conflicts and creating a mapping file.

## Requirements

### Step 1: Discover all files
- Recursively walk the `deep/` directory to find all files at any nesting level.
- Record each file's original relative path (relative to `deep/`).

### Step 2: Detect name conflicts
- Identify files that share the same filename but are in different directories.
- For example: `deep/readme.txt`, `deep/level1/docs/readme.txt`, and `deep/level1/level2/level3/data/readme.txt` all have name `readme.txt`.

### Step 3: Resolve conflicts
- The first file encountered (sorted by path depth ascending, then alphabetically) keeps its original name.
- Subsequent conflicts get a suffix: `_1`, `_2`, etc. appended before the extension.
- Example: `readme.txt`, `readme_1.txt`, `readme_2.txt`.
- Files without conflicts keep their original name.

### Step 4: Create flat directory
- Create `flat/` directory in the task root.
- Copy all files into `flat/` with their resolved names.
- Preserve file contents exactly.

### Step 5: Create mapping.json
- Create `mapping.json` in the task root with this structure:
```json
{
  "total_files": 17,
  "conflicts_resolved": 4,
  "mappings": [
    {
      "original_path": "readme.txt",
      "flat_name": "readme.txt",
      "renamed": false
    },
    {
      "original_path": "level1/docs/readme.txt",
      "flat_name": "readme_1.txt",
      "renamed": true
    }
  ]
}
```
- `original_path` is relative to `deep/`.
- All files must appear in the mappings list.

### Step 6: Verify integrity
- Every file from `deep/` must appear exactly once in `flat/`.
- No file content should be lost or corrupted.
- The mapping must be complete and accurate.

## Constraints
- Pure Python 3.10+, no external dependencies.
- Do not modify the original `deep/` directory.
- Sort files by path depth (shallowest first), then alphabetically, when determining conflict order.
