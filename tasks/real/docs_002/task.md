# Task: Generate Changelog from Commit Messages

## Objective
Parse the structured commit messages in `commits.txt` and generate a well-formatted `CHANGELOG.md` file.

## Input Format
Each line in `commits.txt` follows the pattern:
```
type: description
```
Where `type` is one of: `feat`, `fix`, `docs`, `refactor`, `breaking`

## Requirements

### Step 1: Parse all commit messages
- Read `commits.txt` and parse each line into type and description.
- There are exactly 30 commit messages.

### Step 2: Group by type
- Group commits into categories based on their type prefix.
- Count the number of commits in each category.

### Step 3: Map types to section names
- `breaking` -> "Breaking Changes"
- `feat` -> "Features"  
- `fix` -> "Bug Fixes"
- `docs` -> "Documentation"
- `refactor` -> "Refactoring"

### Step 4: Generate CHANGELOG.md
Create `CHANGELOG.md` in the task root with this structure:
```markdown
# Changelog

## [Unreleased]

### Breaking Changes
- Remove deprecated /api/v1/users endpoint
- ...

### Features
- Add user dashboard with real-time metrics display
- ...

### Bug Fixes
- Resolve null pointer exception in UserService.getProfile
- ...

### Documentation
- Update API documentation for v2 endpoints
- ...

### Refactoring
- Extract database connection logic into ConnectionPool class
- ...

## Summary
- **Total changes:** 30
- **Breaking changes:** 3
- **Features:** 9
- **Bug fixes:** 7
- **Documentation:** 4
- **Refactoring:** 4
```

### Step 5: Section ordering
Sections must appear in this order:
1. Breaking Changes
2. Features
3. Bug Fixes
4. Documentation
5. Refactoring

### Step 6: Description formatting
- Capitalize the first letter of each description.
- Remove the type prefix (e.g., "feat: add" becomes "Add").
- Each entry is a bullet point starting with `- `.

### Step 7: Summary section
- Include a "Summary" section at the bottom with counts per category.
- Use bold for labels (`**Total changes:**`).

### Step 8: Verify completeness
- Every commit from `commits.txt` must appear exactly once in the changelog.
- No duplicates, no omissions.

## Constraints
- Pure Python 3.10+, no external dependencies.
- Output must be valid Markdown.
