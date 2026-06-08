# Task: Implement Unified Config Parser

## Objective
Implement the five stubbed functions in `unified_parser.py` so that the module
can auto-detect whether a config file is in YAML-like or INI-like format,
parse it with the correct backend, normalize the output, and optionally merge
multiple configs together.

## Background
The project already has two working parsers:
- `yaml_parser.py` -- parses simplified YAML (key: value, indented sections)
- `ini_parser.py`  -- parses INI ([section], key=value)

Both return nested dicts, but their structures differ slightly. The unified
parser must present a single, consistent interface to callers.

## Requirements

### 1. `detect_format(text) -> str`
- Return `"yaml"` or `"ini"` based on the content.
- Ignore blank lines and comment lines (`#` or `;` prefix).
- If any line matches `[something]`, return `"ini"`.
- If lines use `=` as separator and no un-indented `:` separators exist,
  return `"ini"`.
- If lines use `:` as separator, return `"yaml"`.
- Raise `ConfigFormatError` if undetermined.

### 2. `normalize(config, source_format) -> dict`
- Convert parser output to canonical form:
  ```python
  {
      "globals": { "key": "value", ... },
      "sections": {
          "section_name": { "key": "value", ... },
          ...
      }
  }
  ```
- For YAML: top-level string values become globals; top-level dict values
  become sections.
- For INI: the `"__global__"` key becomes globals; all other keys become
  sections.

### 3. `parse_config(text) -> dict`
- Detect format, parse with the matching backend, normalize, and return.

### 4. `parse_config_file(filepath) -> dict`
- Read the file and delegate to `parse_config`.

### 5. `merge_configs(*configs) -> dict`
- Accept multiple normalized config dicts.
- Merge globals: later values override earlier for same key.
- Merge sections: merge per-section dicts; later values override within a
  section.  Sections that only appear in one config are preserved.

## Steps (suggested)
1. Read and understand `yaml_parser.py` and `ini_parser.py` output shapes.
2. Implement `detect_format` with the rules above.
3. Implement `normalize` for both source formats.
4. Wire up `parse_config` to call detect -> parse -> normalize.
5. Implement `parse_config_file` (trivial file read + delegate).
6. Implement `merge_configs`.
7. Test with `sample.yaml` and `sample.ini` -- both should produce
   identical normalized output.
8. Run `validate.py` and ensure all tests pass.

## Validation
```
python validate.py
```
All tests should print PASS and exit 0.
