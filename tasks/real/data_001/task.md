# Task: Clean dirty.csv

Clean the CSV file and write the result to `cleaned.csv`:

1. Remove duplicate rows (by id)
2. Remove rows where name is empty
3. Fix invalid emails (must contain @domain.tld format)
4. Remove rows with invalid age (must be 0 < age < 120)
5. Remove rows with negative salary
6. Fill empty department with "Unknown"
7. Lowercase all emails
8. Output should be sorted by id
