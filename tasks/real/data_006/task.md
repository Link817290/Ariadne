# Task: Time-Series Anomaly Detection

## Objective
Analyze a time-series dataset of 100 sensor readings to detect anomalies using statistical methods (z-score or IQR). The data contains 5 injected anomalies of different types: value spikes, value drops, and null/missing values.

## Input Files

- **timeseries.csv** - 100 rows with columns: `timestamp` (ISO 8601), `value` (float, may be empty for nulls)

## Anomaly Types
1. **spike** - value significantly higher than surrounding data (z-score > 3 or above upper IQR fence)
2. **drop** - value significantly lower than surrounding data (z-score < -3 or below lower IQR fence)
3. **null** - missing/empty value field

## Steps

1. Read `timeseries.csv` and parse all rows, noting the row index (0-based).
2. Identify null/missing values first - these are anomalies of type "null".
3. For non-null values, convert to float and collect into a numeric array.
4. Compute the mean and standard deviation of the non-null values.
5. Alternatively, compute Q1, Q3, and IQR for the non-null values.
6. For z-score method: flag values where |z-score| > 3.0.
7. For IQR method: flag values below Q1 - 1.5*IQR or above Q3 + 1.5*IQR.
8. Classify each anomaly as "spike" (unusually high), "drop" (unusually low), or "null" (missing).
9. Collect all anomalies into a list of objects: `{"index": <0-based row index>, "value": <original value or null>, "type": "<spike|drop|null>"}`.
10. Sort anomalies by index ascending.
11. Write the list to `anomalies.json` as a JSON array.
12. Verify that exactly 5 anomalies were detected.
13. Run `validate.py` to confirm correctness.

## Expected Output
`anomalies.json` containing a JSON array of exactly 5 anomaly objects, each with index, value, and type fields.

## Hints
- The anomalies are significant enough that either z-score or IQR should catch them.
- Null values won't have a numeric value - represent them as `null` in JSON.
- The normal data oscillates roughly between 88 and 115.

## Constraints
- Pure Python only (no numpy, scipy, or external libraries)
- Must detect all 5 anomalies with correct types
