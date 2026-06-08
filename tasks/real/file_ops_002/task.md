# Task: Find and report duplicate files

Create a Python script `find_dupes.py` in this directory that:

1. Scans the `files/` subdirectory
2. Detects files with identical content (using hash comparison)
3. Writes `duplicates.json`: a list of groups, each group is a list of paths with identical content
4. Only include groups with 2+ files
