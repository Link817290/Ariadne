# Task: Organize files by extension

Create a Python script `organize.py` in this directory that:

1. Reads the `messy/` subdirectory
2. Creates subdirectories by file extension (e.g., `organized/txt/`, `organized/csv/`, `organized/json/`)
3. Copies each file into the appropriate extension directory
4. Creates a `manifest.json` listing: {"extension": ["filename1", "filename2", ...]}
5. Files with no extension go into `organized/other/`
