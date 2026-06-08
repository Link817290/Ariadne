# Task: Extract Structured Data from Meeting Notes

## Objective
Parse three meeting note files (`meeting1.md`, `meeting2.md`, `meeting3.md`) and extract structured data into a single `summary.json` file.

## Requirements

### Step 1: Parse meeting1.md
- Extract the date from the heading: `January 15, 2024`
- Extract attendees list (5 people with names and roles)
- Extract decisions (3 decisions)
- Extract action items (5 items, each with owner, task description, and due date)

### Step 2: Parse meeting2.md
- Extract date from the `**Date:**` field: `February 8, 2024`
- Extract attendees from `**Present:**` line (5 people with names and roles)
- Extract decisions (4 decisions)
- Extract action items from the table (6 items with owner, task, due date)

### Step 3: Parse meeting3.md
- Extract date from `Date:` line: `March 12, 2024`
- Extract attendees from the bullet list (5 people with names and roles)
- Extract decisions (5 decisions, prefixed with `DECISION:`)
- Extract action items (7 items with owner, task, due date)

### Step 4: Create summary.json
Output `summary.json` in the task root with this structure:
```json
{
  "meetings": [
    {
      "date": "2024-01-15",
      "title": "Engineering Sync",
      "attendees": [
        {"name": "Sarah Chen", "role": "Engineering Lead"},
        ...
      ],
      "decisions": [
        "Adopt TypeScript for all new frontend code",
        ...
      ],
      "action_items": [
        {
          "owner": "Sarah Chen",
          "task": "Open security engineer requisition",
          "due_date": "2024-01-19"
        },
        ...
      ]
    },
    ...
  ],
  "totals": {
    "total_meetings": 3,
    "total_attendees_unique": 13,
    "total_decisions": 12,
    "total_action_items": 18
  }
}
```

### Step 5: Date formatting
- All dates must be in ISO format: `YYYY-MM-DD`.
- Parse natural language dates like "January 15, 2024" -> "2024-01-15", "Feb 22" (infer year from meeting date) -> "2024-02-22", "Mar 19" -> "2024-03-19".

### Step 6: Attendee deduplication
- `totals.total_attendees_unique` should count distinct people across all meetings.
- Sarah Chen and Tom Williams appear in both meeting 1 and meeting 3 -- count each only once.

### Step 7: Normalize decision text
- Strip markdown formatting (bold markers, etc.) from decision text.
- Each decision should be a clean, readable sentence or phrase.

### Step 8: Validate completeness
- Ensure no attendees, decisions, or action items are missed.
- Action item owners should match attendee names exactly.

## Constraints
- Pure Python 3.10+, no external dependencies.
- Handle the three different formatting styles robustly.
