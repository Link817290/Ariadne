import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import json
from pathlib import Path


EXPECTED = {
    "meeting1": {
        "date": "2024-01-15",
        "title": "Engineering Sync",
        "attendees": [
            {"name": "Sarah Chen", "role": "Engineering Lead"},
            {"name": "Marcus Johnson", "role": "Backend Dev"},
            {"name": "Priya Patel", "role": "Frontend Dev"},
            {"name": "Tom Williams", "role": "DevOps"},
            {"name": "Lisa Rodriguez", "role": "QA"},
        ],
        "num_decisions": 3,
        "decision_keywords": ["TypeScript", "bi-weekly", "security engineer"],
        "num_action_items": 5,
        "action_owners": ["Sarah Chen", "Tom Williams", "Marcus Johnson", "Priya Patel", "Lisa Rodriguez"],
    },
    "meeting2": {
        "date": "2024-02-08",
        "title": "Product Strategy Meeting",
        "attendees": [
            {"name": "David Park", "role": "PM"},
            {"name": "Rachel Kim", "role": "Design"},
            {"name": "Alex Turner", "role": "Engineering"},
            {"name": "Nadia Okafor", "role": "Marketing"},
            {"name": "James Lee", "role": "Data Science"},
        ],
        "num_decisions": 4,
        "decision_keywords": ["dark mode", "March 1st", "AI features", "user research budget"],
        "num_action_items": 6,
        "action_owners": ["Rachel Kim", "Alex Turner", "James Lee", "Nadia Okafor", "David Park", "Rachel Kim"],
    },
    "meeting3": {
        "date": "2024-03-12",
        "title": "Infrastructure Planning",
        "attendees": [
            {"name": "Tom Williams", "role": "DevOps Lead"},
            {"name": "Sarah Chen", "role": "Engineering Lead"},
            {"name": "Carlos Mendez", "role": "SRE"},
            {"name": "Amy Zhang", "role": "Database Admin"},
            {"name": "Frank O'Brien", "role": "Security"},
        ],
        "num_decisions": 5,
        "decision_keywords": ["Aurora", "rate limiting", "cross-region", "RPO", "Terraform"],
        "num_action_items": 7,
        "action_owners": ["Amy Zhang", "Frank O'Brien", "Frank O'Brien", "Carlos Mendez", "Tom Williams", "Sarah Chen", "Carlos Mendez"],
    },
}

TOTAL_UNIQUE_ATTENDEES = 13  # 5 + 5 + 5 - 2 (Sarah Chen and Tom Williams overlap)


def validate():
    task_dir = Path(os.path.dirname(__file__))
    summary_path = task_dir / "summary.json"

    # Step 1: Check summary.json exists
    if not summary_path.is_file():
        return "FAIL: summary.json does not exist"

    try:
        with open(summary_path, "r", encoding="utf-8") as f:
            summary = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return f"FAIL: summary.json is not valid JSON: {e}"

    # Step 2: Check top-level structure
    if "meetings" not in summary:
        return "FAIL: summary.json missing 'meetings' key"
    if "totals" not in summary:
        return "FAIL: summary.json missing 'totals' key"

    meetings = summary["meetings"]
    if len(meetings) != 3:
        return f"FAIL: expected 3 meetings, found {len(meetings)}"

    # Step 3: Validate each meeting
    for i, (key, expected) in enumerate(EXPECTED.items()):
        meeting = meetings[i]

        for field in ("date", "title", "attendees", "decisions", "action_items"):
            if field not in meeting:
                return f"FAIL: meeting {i+1} missing field '{field}'"

        # Check date
        if meeting["date"] != expected["date"]:
            return f"FAIL: meeting {i+1} date='{meeting['date']}' expected '{expected['date']}'"

        # Check attendee count
        if len(meeting["attendees"]) != len(expected["attendees"]):
            return f"FAIL: meeting {i+1} has {len(meeting['attendees'])} attendees, expected {len(expected['attendees'])}"

        # Check attendee names
        actual_names = {a["name"] for a in meeting["attendees"]}
        expected_names = {a["name"] for a in expected["attendees"]}
        if actual_names != expected_names:
            missing = expected_names - actual_names
            return f"FAIL: meeting {i+1} missing attendees: {missing}"

        # Check attendees have roles
        for attendee in meeting["attendees"]:
            if "name" not in attendee or "role" not in attendee:
                return f"FAIL: meeting {i+1} attendee missing name or role"
            if not attendee["role"]:
                return f"FAIL: meeting {i+1} attendee '{attendee['name']}' has empty role"

        # Check decisions count
        if len(meeting["decisions"]) != expected["num_decisions"]:
            return f"FAIL: meeting {i+1} has {len(meeting['decisions'])} decisions, expected {expected['num_decisions']}"

        # Check decision keywords present
        all_decisions_text = " ".join(meeting["decisions"]).lower()
        for kw in expected["decision_keywords"]:
            if kw.lower() not in all_decisions_text:
                return f"FAIL: meeting {i+1} decisions missing keyword '{kw}'"

        # Check no markdown formatting in decisions
        for d in meeting["decisions"]:
            if "**" in d or "__" in d:
                return f"FAIL: meeting {i+1} decision still has markdown: '{d}'"

        # Check action items count
        if len(meeting["action_items"]) != expected["num_action_items"]:
            return f"FAIL: meeting {i+1} has {len(meeting['action_items'])} action items, expected {expected['num_action_items']}"

        # Check action item structure
        for ai in meeting["action_items"]:
            for field in ("owner", "task", "due_date"):
                if field not in ai:
                    return f"FAIL: meeting {i+1} action item missing field '{field}'"
            # Check due_date format
            if not ai["due_date"] or len(ai["due_date"]) != 10 or ai["due_date"][4] != "-":
                return f"FAIL: meeting {i+1} action item has invalid due_date format: '{ai['due_date']}'"

        # Check action item owners
        actual_owners = [ai["owner"] for ai in meeting["action_items"]]
        expected_owners_set = set(expected["action_owners"])
        actual_owners_set = set(actual_owners)
        if not expected_owners_set.issubset(actual_owners_set):
            missing = expected_owners_set - actual_owners_set
            return f"FAIL: meeting {i+1} missing action item owners: {missing}"

    # Step 4: Check totals
    totals = summary["totals"]
    for field in ("total_meetings", "total_attendees_unique", "total_decisions", "total_action_items"):
        if field not in totals:
            return f"FAIL: totals missing field '{field}'"

    if totals["total_meetings"] != 3:
        return f"FAIL: total_meetings={totals['total_meetings']} expected 3"

    if totals["total_attendees_unique"] != TOTAL_UNIQUE_ATTENDEES:
        return f"FAIL: total_attendees_unique={totals['total_attendees_unique']} expected {TOTAL_UNIQUE_ATTENDEES}"

    expected_total_decisions = sum(e["num_decisions"] for e in EXPECTED.values())
    if totals["total_decisions"] != expected_total_decisions:
        return f"FAIL: total_decisions={totals['total_decisions']} expected {expected_total_decisions}"

    expected_total_actions = sum(e["num_action_items"] for e in EXPECTED.values())
    if totals["total_action_items"] != expected_total_actions:
        return f"FAIL: total_action_items={totals['total_action_items']} expected {expected_total_actions}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
