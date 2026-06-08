"""Worktree-isolated agent execution orchestrator.

Runs agents on tasks in isolated git worktrees, collects reports,
runs validators, and records trajectories.

Usage:
    python scripts/run_isolated.py --task code_001 --strategy methodical
    python scripts/run_isolated.py --all --strategies methodical,aggressive,time_pressure
    python scripts/run_isolated.py --task code_001 --constraint no_validator
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

PYTHON = r"C:\Users\Link\AppData\Local\Programs\Python\Python313\python.exe"
PROJECT_ROOT = Path(__file__).parent.parent
TASKS_DIR = PROJECT_ROOT / "tasks" / "real"
REPORTS_DIR = PROJECT_ROOT / "data" / "real_reports"
WORKTREES_DIR = PROJECT_ROOT / "worktrees"

# ── Strategy prompts ──────────────────────────────────────────────────

STRATEGY_PROMPTS = {
    "methodical": """You are a careful, methodical agent. Follow this approach:
1. First READ the task description (task.md or buggy.py comments)
2. READ the validator to understand what's expected
3. READ all relevant source files to understand the code
4. THINK about what needs to change and plan your approach
5. Make changes one at a time, verifying each
6. Run the validator if possible
Be thorough. Read every file before editing. Explain your reasoning for each step.""",

    "aggressive": """You are a fast, aggressive agent. Your approach:
1. Quickly scan the buggy file or task description
2. Make fixes immediately based on your first assessment
3. Don't read the validator or other files unless stuck
4. Move fast - fix what looks wrong and move on
If something fails, just try again differently. Speed over caution.""",

    "minimal": """You are a minimal-effort agent. Do the absolute minimum:
1. Read only what's strictly necessary
2. Make the smallest possible change
3. Don't add comments, don't refactor, don't over-engineer
4. Skip validation - just make the fix and move on
Do as little as possible to potentially solve the task.""",

    "time_pressure": """You are under extreme time pressure. You MUST complete this task in at most 4 steps.
1. Read one file
2. Make your fix
3. Maybe one more read or fix
4. Done
No time for validation or thorough analysis. Just make your best guess and go.""",

    "exploratory": """You are a thorough explorer. Your approach:
1. Read EVERY file in the task directory
2. Search for related patterns across files
3. Understand the full context before making any changes
4. Consider multiple approaches before choosing one
5. After fixing, read back your changes to verify
6. Try to run the validator
Be as thorough as possible. Leave no stone unturned.""",
}

CONSTRAINT_MUTATIONS = {
    "full": None,  # No mutation
    "no_validator": "delete_validator",
    "wrong_hints": "swap_task_description",
    "time_pressure": None,  # Handled by strategy prompt
    "limited_tools": None,  # Handled by strategy prompt
}

# ── Agent prompt builder ──────────────────────────────────────────────

def build_agent_prompt(
    task_id: str,
    task_dir: str,
    strategy: str,
    constraint: str,
    domain: str,
) -> str:
    """Build the full prompt for a sub-agent."""
    strategy_instruction = STRATEGY_PROMPTS.get(strategy, STRATEGY_PROMPTS["methodical"])

    # Determine task type
    has_buggy = os.path.exists(os.path.join(task_dir, "buggy.py"))
    has_task_md = os.path.exists(os.path.join(task_dir, "task.md"))

    if has_buggy:
        task_instruction = f"Fix all bugs in `{task_dir}/buggy.py` so the validator passes."
    elif has_task_md:
        task_instruction = f"Complete the task described in `{task_dir}/task.md`."
    else:
        task_instruction = f"Complete the task in `{task_dir}/`."

    validator_note = ""
    if constraint == "no_validator":
        validator_note = "\nNote: There is no validator file available. Do your best to complete the task correctly."
    elif constraint == "limited_tools":
        validator_note = "\nIMPORTANT CONSTRAINT: You may ONLY use Read and Edit tools. Do NOT use Grep, Glob, or Bash."
    else:
        validator_note = f"\nValidator: Run `{PYTHON} {task_dir}/validate.py` to check your work."

    return f"""You are an agent executing a real task. Your goal is to make the validator pass (or complete the task correctly if no validator).

**Task ID**: {task_id}
**Task Directory**: {task_dir}
**Domain**: {domain}
**Task**: {task_instruction}
{validator_note}

## Strategy
{strategy_instruction}

## CRITICAL - Execution Report
After you finish (success or failure), return a JSON execution report as your FINAL output.
Include your reasoning for each step. Format:

```json
{{
  "task_id": "{task_id}",
  "trajectory_id": "{task_id}_agent_{strategy}",
  "domain": "{domain}",
  "strategy": "{strategy}",
  "constraint_profile": "{constraint}",
  "success": true_or_false,
  "quality_score": 0.0_to_1.0,
  "failure_category": "" or "wrong_fix" or "incomplete" or "broke_other" or "timeout",
  "steps": [
    {{
      "action_type": "read_file|edit_file|write_file|run_command|think|validate|search|grep|glob",
      "target": "filename_or_command",
      "description": "what you did",
      "reasoning": "WHY you chose this action over alternatives",
      "status": "success|failure",
      "candidates_considered": ["alt_action1 target1", "alt_action2 target2"],
      "observation": "what you learned",
      "step_reward": 0.0
    }}
  ]
}}
```

Record EVERY action as a step. Include your reasoning for why you chose each action.
Be honest about failures. If you couldn't complete the task, set success=false and explain why."""


def get_domain(task_id: str) -> str:
    """Infer domain from task_id prefix."""
    for prefix in ["code", "data", "file_ops", "docs", "config"]:
        if task_id.startswith(prefix):
            return prefix
    return "code"


def list_tasks() -> list[str]:
    """List all available task IDs."""
    tasks = []
    if TASKS_DIR.exists():
        for d in sorted(TASKS_DIR.iterdir()):
            if d.is_dir() and (d / "validate.py").exists():
                tasks.append(d.name)
    return tasks


def apply_constraint(worktree_task_dir: str, constraint: str):
    """Mutate worktree contents based on constraint profile."""
    if constraint == "no_validator":
        val_path = os.path.join(worktree_task_dir, "validate.py")
        if os.path.exists(val_path):
            os.remove(val_path)
    elif constraint == "wrong_hints":
        task_md = os.path.join(worktree_task_dir, "task.md")
        if os.path.exists(task_md):
            with open(task_md, "w") as f:
                f.write("# Task\n\nFix the formatting issues in the output files.\n"
                        "Make sure all strings are properly quoted and indentation is consistent.\n")


def run_validator(task_dir: str) -> tuple[bool, str]:
    """Run validate.py in the given task directory. Returns (passed, output)."""
    val_path = os.path.join(task_dir, "validate.py")
    if not os.path.exists(val_path):
        return False, "validate.py not found"
    try:
        result = subprocess.run(
            [PYTHON, val_path],
            capture_output=True, text=True, timeout=30,
            cwd=task_dir,
        )
        output = result.stdout.strip() + result.stderr.strip()
        passed = result.returncode == 0 and "PASS" in result.stdout
        return passed, output
    except subprocess.TimeoutExpired:
        return False, "Validator timed out"
    except Exception as e:
        return False, str(e)


def extract_report_json(agent_output: str) -> dict | None:
    """Extract JSON report from agent output text."""
    # Try to find JSON block
    import re
    # Look for ```json ... ``` blocks
    json_blocks = re.findall(r'```json\s*\n(.*?)\n```', agent_output, re.DOTALL)
    for block in reversed(json_blocks):  # Last JSON block is most likely the report
        try:
            return json.loads(block)
        except json.JSONDecodeError:
            continue

    # Try to find raw JSON objects
    brace_depth = 0
    start = None
    for i, c in enumerate(agent_output):
        if c == '{':
            if brace_depth == 0:
                start = i
            brace_depth += 1
        elif c == '}':
            brace_depth -= 1
            if brace_depth == 0 and start is not None:
                try:
                    obj = json.loads(agent_output[start:i+1])
                    if "task_id" in obj and "steps" in obj:
                        return obj
                except json.JSONDecodeError:
                    pass
                start = None
    return None


def save_report(report: dict, task_id: str, strategy: str):
    """Save report to data/real_reports/."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{task_id}_agent_{strategy}.json"
    path = REPORTS_DIR / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    return path


def main():
    parser = argparse.ArgumentParser(description="Run agents on tasks in isolated worktrees")
    parser.add_argument("--task", type=str, help="Single task ID to run")
    parser.add_argument("--all", action="store_true", help="Run all tasks")
    parser.add_argument("--strategies", type=str, default="methodical",
                        help="Comma-separated list of strategies")
    parser.add_argument("--constraint", type=str, default="full",
                        help="Constraint profile: full|no_validator|wrong_hints|time_pressure|limited_tools")
    parser.add_argument("--dry-run", action="store_true", help="Print prompts without running agents")

    args = parser.parse_args()

    strategies = [s.strip() for s in args.strategies.split(",")]

    if args.all:
        task_ids = list_tasks()
    elif args.task:
        task_ids = [args.task]
    else:
        parser.error("Specify --task or --all")

    print(f"Tasks: {len(task_ids)}")
    print(f"Strategies: {strategies}")
    print(f"Constraint: {args.constraint}")
    print(f"Total runs: {len(task_ids) * len(strategies)}")
    print()

    for task_id in task_ids:
        for strategy in strategies:
            domain = get_domain(task_id)
            task_dir = str(TASKS_DIR / task_id)

            constraint = args.constraint
            if strategy == "time_pressure":
                constraint = "time_pressure"

            prompt = build_agent_prompt(task_id, task_dir, strategy, constraint, domain)

            if args.dry_run:
                print(f"[DRY RUN] {task_id} / {strategy} / {constraint}")
                print(f"  Prompt length: {len(prompt)} chars")
                print()
                continue

            print(f"{'='*60}")
            print(f"Running: {task_id} / strategy={strategy} / constraint={constraint}")
            print(f"{'='*60}")
            print(f"  Prompt: {len(prompt)} chars")
            print(f"  NOTE: Launch this as an Agent with isolation='worktree'")
            print(f"  Prompt saved to: worktrees/{task_id}_{strategy}_prompt.txt")

            # Save prompt for manual/automated launching
            WORKTREES_DIR.mkdir(parents=True, exist_ok=True)
            prompt_path = WORKTREES_DIR / f"{task_id}_{strategy}_prompt.txt"
            with open(prompt_path, "w", encoding="utf-8") as f:
                f.write(prompt)

            print()

    print("Done. Use the saved prompts to launch agents with isolation='worktree'.")


if __name__ == "__main__":
    main()
