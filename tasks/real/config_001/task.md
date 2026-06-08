# Task: Migrate YAML Configuration to TOML

## Objective
Convert `config.yaml` to `config.toml`, preserving all values, structure, and comments.

## Requirements

### Step 1: Parse the YAML file
- Read and parse `config.yaml`.
- Note: You must parse this manually or use Python's built-in capabilities. Do NOT use the `yaml` or `pyyaml` library (treat as external dependency).
- The YAML file uses standard features: nested mappings, sequences (arrays), strings, integers, floats, booleans.

### Step 2: Extract comments
- Identify all comments in the YAML file (lines starting with `#` or inline comments after `#`).
- Map comments to the nearest following or preceding key for placement in TOML.

### Step 3: Convert to TOML structure
- Top-level keys become TOML tables: `[app]`, `[database]`, etc.
- Nested keys become dotted tables: `[database.pool]`, `[server.cors]`, etc.
- Arrays of strings become TOML arrays: `allowed_origins = ["https://...", ...]`
- Booleans: YAML `true`/`false` -> TOML `true`/`false`
- Integers stay integers, strings stay quoted strings.

### Step 4: Write config.toml
- Output `config.toml` in the task root.
- Place comments (prefixed with `#`) above the relevant keys or sections.
- Use standard TOML formatting:
  - `[section]` headers for tables
  - `key = value` for assignments  
  - Blank lines between sections

### Step 5: Preserve all values exactly
- String values must match exactly.
- Numeric values must be identical.
- Boolean values must be preserved.
- Array contents and order must be preserved.

### Step 6: Handle nested structures
- `database.pool` should become `[database.pool]` or `[database] ... pool.min_connections = 5` etc.
- `server.cors` and `server.rate_limit` should be proper sub-tables.
- `monitoring.thresholds` should be a sub-table.

### Step 7: Validate round-trip
- Every key-value pair in the YAML must have a corresponding entry in the TOML.
- No data loss, no type changes.

### Step 8: Format cleanly
- Consistent indentation (no indentation needed in TOML, just section headers).
- Blank line between sections for readability.

## Constraints
- Pure Python 3.10+, no external dependencies (no pyyaml, no toml/tomli for writing).
- You may use `tomllib` (Python 3.11+ stdlib) for reading/validating TOML, but must write TOML manually.
- You must parse the YAML manually (it uses only basic features).
