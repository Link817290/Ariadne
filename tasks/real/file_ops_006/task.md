# Task: Fix Mixed Line Endings and Encoding

## Setup
First, run `python create_test_files.py` in this directory to generate the test files in `files/`.

## Objective
Normalize all text files in `files/` to UTF-8 encoding with Unix (`\n`) line endings and no BOM. Output to `fixed/`.

## Input Files (created by create_test_files.py)
- `windows_endings.txt` - UTF-8 with `\r\n` line endings
- `unix_endings.txt` - UTF-8 with `\n` line endings (already correct)
- `old_mac_endings.txt` - UTF-8 with `\r` line endings (classic Mac)
- `latin1_encoded.txt` - Latin-1 (ISO-8859-1) encoding with `\r\n` endings
- `bom_file.txt` - UTF-8 with BOM (`\xef\xbb\xbf`) prefix and `\r\n` endings
- `mixed_endings.txt` - UTF-8 with a mix of `\r\n`, `\n`, and `\r` within the same file

## Requirements

### Step 1: Detect encoding of each file
- Try to detect whether each file is UTF-8, UTF-8 with BOM, or Latin-1.
- You may use heuristics or try/except decoding.

### Step 2: Detect line ending style
- Analyze each file's raw bytes to determine line ending type(s): `\r\n`, `\n`, `\r`, or mixed.

### Step 3: Convert encoding
- Convert all files to UTF-8 (no BOM).
- For Latin-1 files, decode as Latin-1 and re-encode as UTF-8.
- For BOM files, strip the BOM bytes.

### Step 4: Normalize line endings
- Replace all `\r\n` with `\n`.
- Replace all remaining standalone `\r` with `\n`.
- Result should contain only `\n` line endings.

### Step 5: Write to fixed/
- Create `fixed/` directory in the task root.
- Write each normalized file with its original filename.
- Ensure output is written in binary mode to prevent platform-specific line ending conversion.

### Step 6: Create report.json
- Create `report.json` in the task root:
```json
{
  "files_processed": 6,
  "changes": [
    {
      "filename": "windows_endings.txt",
      "original_encoding": "utf-8",
      "original_line_endings": "crlf",
      "had_bom": false,
      "changes_made": ["converted crlf to lf"]
    },
    {
      "filename": "latin1_encoded.txt",
      "original_encoding": "latin-1",
      "original_line_endings": "crlf",
      "had_bom": false,
      "changes_made": ["converted latin-1 to utf-8", "converted crlf to lf"]
    }
  ]
}
```
- Valid `original_line_endings` values: `"lf"`, `"crlf"`, `"cr"`, `"mixed"`
- Valid `original_encoding` values: `"utf-8"`, `"latin-1"`, `"utf-8-bom"`

### Step 7: Verify all outputs
- Every file in `fixed/` should be valid UTF-8.
- No file should contain `\r` bytes.
- No file should start with BOM bytes.
- Text content should be preserved (same characters, just different encoding/line endings).

## Constraints
- Pure Python 3.10+, no external dependencies (no chardet).
- Do not modify original files.
