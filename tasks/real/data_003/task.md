# Task: Filter and transform JSON records

Read `records.json` and produce `output.json`:

1. Filter to only records with score >= 80
2. Add a field `grade`: "A" if score>=90, "B" if score>=80
3. Flatten the `tags` field into a comma-separated string
4. Sort by score descending
5. Output as a JSON array
