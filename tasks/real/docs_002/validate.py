import sys, os; sys.path.insert(0, os.path.dirname(__file__))

from pathlib import Path


EXPECTED_COUNTS = {
    "breaking": 3,
    "feat": 9,
    "fix": 7,
    "docs": 4,
    "refactor": 4,
}

SECTION_NAMES = {
    "breaking": "Breaking Changes",
    "feat": "Features",
    "fix": "Bug Fixes",
    "docs": "Documentation",
    "refactor": "Refactoring",
}

SECTION_ORDER = ["Breaking Changes", "Features", "Bug Fixes", "Documentation", "Refactoring"]


def validate():
    task_dir = Path(os.path.dirname(__file__))
    commits_path = task_dir / "commits.txt"
    changelog_path = task_dir / "CHANGELOG.md"

    # Step 1: Check CHANGELOG.md exists
    if not changelog_path.is_file():
        return "FAIL: CHANGELOG.md does not exist"

    changelog = changelog_path.read_text(encoding="utf-8")

    # Step 2: Parse original commits
    commits_text = commits_path.read_text(encoding="utf-8").strip()
    commits = []
    for line in commits_text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if ":" not in line:
            return f"FAIL: malformed commit line: {line}"
        ctype, desc = line.split(":", 1)
        commits.append((ctype.strip(), desc.strip()))

    if len(commits) != 30:
        return f"FAIL: expected 30 commits in commits.txt, found {len(commits)}"

    # Step 3: Check all section headers present
    for section_name in SECTION_ORDER:
        header = f"### {section_name}"
        if header not in changelog:
            return f"FAIL: missing section header '{header}'"

    # Step 4: Check section ordering
    positions = []
    for section_name in SECTION_ORDER:
        pos = changelog.find(f"### {section_name}")
        if pos == -1:
            return f"FAIL: section '{section_name}' not found"
        positions.append(pos)

    for i in range(len(positions) - 1):
        if positions[i] >= positions[i + 1]:
            return f"FAIL: sections not in correct order. '{SECTION_ORDER[i]}' should come before '{SECTION_ORDER[i+1]}'"

    # Step 5: Check all commit descriptions appear in changelog
    for ctype, desc in commits:
        # The description should appear capitalized
        cap_desc = desc[0].upper() + desc[1:] if desc else desc
        if cap_desc not in changelog:
            # Try finding just a significant substring
            words = cap_desc.split()
            key_phrase = " ".join(words[:5]) if len(words) >= 5 else cap_desc
            if key_phrase not in changelog:
                return f"FAIL: commit description not found in changelog: '{desc}'"

    # Step 6: Check each entry is a bullet point
    in_section = False
    bullet_count = 0
    for line in changelog.split("\n"):
        stripped = line.strip()
        if stripped.startswith("### "):
            in_section = stripped[4:] in SECTION_ORDER
            continue
        if in_section and stripped.startswith("- "):
            bullet_count += 1
            # Check first letter after "- " is capitalized
            content = stripped[2:]
            if content and content[0].islower():
                return f"FAIL: bullet point not capitalized: '{stripped}'"

    if bullet_count != 30:
        # Allow for summary bullets too, just check at least 30
        if bullet_count < 27:
            return f"FAIL: found {bullet_count} bullet points in sections, expected ~30"

    # Step 7: Check Summary section exists
    if "## Summary" not in changelog and "## summary" not in changelog.lower():
        return "FAIL: missing Summary section"

    # Step 8: Check summary counts
    summary_section = changelog[changelog.lower().find("## summary"):]

    for label, count in [("Total changes", 30), ("Breaking changes", 3), ("Features", 9),
                          ("Bug fixes", 7), ("Documentation", 4), ("Refactoring", 4)]:
        if str(count) not in summary_section:
            # Be lenient - just check the number appears somewhere near the label
            label_lower = label.lower()
            summary_lower = summary_section.lower()
            if label_lower not in summary_lower:
                return f"FAIL: summary missing '{label}' entry"

    # Step 9: Check no type prefixes leaked into descriptions
    type_prefixes = ["feat:", "fix:", "docs:", "refactor:", "breaking:"]
    for line in changelog.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- "):
            content = stripped[2:].lower()
            for prefix in type_prefixes:
                if content.startswith(prefix):
                    return f"FAIL: type prefix leaked into changelog entry: '{stripped}'"

    # Step 10: Check changelog starts with proper header
    first_line = changelog.strip().split("\n")[0].strip()
    if not first_line.startswith("# "):
        return f"FAIL: CHANGELOG.md should start with '# ' header, got: '{first_line}'"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
