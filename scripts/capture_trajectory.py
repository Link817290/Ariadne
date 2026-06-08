"""Capture real agent trajectory from worktree git diff + validator + agent output.

Instead of relying on agent self-reports, this script:
1. Runs `git diff` in the worktree to see exactly what the agent changed
2. Runs the validator to get objective pass/fail
3. Parses the agent's return text to extract tool call sequence
4. Combines everything into a rich trajectory record

Usage:
    python scripts/capture_trajectory.py \
        --worktree worktrees/code_001_methodical \
        --task code_001 \
        --strategy methodical \
        --agent-output "the agent's return text" \
        --output data/real_reports/code_001_methodical.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PYTHON = r"C:\Users\Link\AppData\Local\Programs\Python\Python313\python.exe"
PROJECT_ROOT = Path(__file__).parent.parent


def get_git_diff(worktree_path: str) -> dict:
    """Get detailed git diff from worktree."""
    result = subprocess.run(
        ["git", "diff", "--stat"],
        capture_output=True, text=True, cwd=worktree_path,
    )
    stat = result.stdout.strip()

    result = subprocess.run(
        ["git", "diff"],
        capture_output=True, text=True, cwd=worktree_path,
    )
    full_diff = result.stdout.strip()

    # Parse changed files
    result = subprocess.run(
        ["git", "diff", "--name-status"],
        capture_output=True, text=True, cwd=worktree_path,
    )
    changed_files = []
    for line in result.stdout.strip().split("\n"):
        if line.strip():
            parts = line.split("\t")
            if len(parts) >= 2:
                changed_files.append({
                    "status": parts[0],  # M=modified, A=added, D=deleted
                    "file": parts[1],
                })

    # Get per-file diffs
    file_diffs = {}
    for cf in changed_files:
        result = subprocess.run(
            ["git", "diff", "--", cf["file"]],
            capture_output=True, text=True, cwd=worktree_path,
        )
        file_diffs[cf["file"]] = result.stdout.strip()

    # Count lines added/removed
    lines_added = full_diff.count("\n+") - full_diff.count("\n+++")
    lines_removed = full_diff.count("\n-") - full_diff.count("\n---")

    return {
        "stat": stat,
        "full_diff": full_diff,
        "changed_files": changed_files,
        "file_diffs": file_diffs,
        "lines_added": lines_added,
        "lines_removed": lines_removed,
        "num_files_changed": len(changed_files),
    }


def get_new_files(worktree_path: str) -> list[dict]:
    """Get untracked (newly created) files."""
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        capture_output=True, text=True, cwd=worktree_path,
    )
    new_files = []
    for line in result.stdout.strip().split("\n"):
        if line.startswith("??"):
            filepath = line[3:].strip()
            full = os.path.join(worktree_path, filepath)
            size = os.path.getsize(full) if os.path.exists(full) else 0
            # Read content for small files
            content = ""
            if size < 10000 and os.path.isfile(full):
                try:
                    with open(full, "r", encoding="utf-8") as f:
                        content = f.read()
                except Exception:
                    content = f"<binary or unreadable, {size} bytes>"
            new_files.append({
                "file": filepath,
                "size": size,
                "content_preview": content[:2000] if content else "",
            })
    return new_files


def run_validator(worktree_path: str, task_id: str) -> dict:
    """Run the task validator and capture full output."""
    task_dir = os.path.join(worktree_path, "tasks", "real", task_id)
    val_path = os.path.join(task_dir, "validate.py")

    if not os.path.exists(val_path):
        return {"passed": False, "output": "validate.py not found", "exit_code": -1}

    try:
        # Run with cwd set to task_dir so relative paths work
        result = subprocess.run(
            [PYTHON, "validate.py"],
            capture_output=True, text=True, timeout=30,
            cwd=task_dir,
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            output += "\nSTDERR: " + result.stderr.strip()

        passed = result.returncode == 0 and "PASS" in result.stdout
        return {
            "passed": passed,
            "output": output,
            "exit_code": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"passed": False, "output": "Validator timed out (30s)", "exit_code": -2}
    except Exception as e:
        return {"passed": False, "output": str(e), "exit_code": -3}


def parse_agent_text(agent_text: str) -> list[dict]:
    """Extract tool call sequence from agent's return text.

    Looks for patterns like:
    - "I read buggy.py" / "Reading validate.py"
    - "I edited/fixed line X" / "Changed X to Y"
    - "Ran the validator" / "Running validate.py"
    - File path mentions
    """
    steps = []
    lines = agent_text.split("\n")

    # Heuristic patterns for common agent actions
    patterns = [
        (r"(?:I |I\'ll |Let me )?(?:read|reading|Read)\s+[`\"]?([^\s`\"]+)", "read_file"),
        (r"(?:I |Let me )?(?:edit|editing|fix|fixing|chang|modif)\w*\s+[`\"]?([^\s`\"]+)", "edit_file"),
        (r"(?:I |Let me )?(?:writ|creat)\w+\s+[`\"]?([^\s`\"]+)", "write_file"),
        (r"(?:I |Let me )?(?:ran|run|running|execut)\w*\s+(?:the\s+)?(?:validator|validate)", "validate"),
        (r"(?:I |Let me )?(?:search|grep|find|look)\w*", "search"),
        (r"(?:think|analyz|reason|consider|plan)\w*", "think"),
    ]

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped or len(line_stripped) < 5:
            continue
        for pattern, action_type in patterns:
            match = re.search(pattern, line_stripped, re.IGNORECASE)
            if match:
                target = match.group(1) if match.lastindex else ""
                steps.append({
                    "action_type": action_type,
                    "target": target,
                    "raw_text": line_stripped[:200],
                })
                break

    return steps


def extract_json_report(agent_text: str) -> dict | None:
    """Try to extract a JSON report if the agent included one."""
    json_blocks = re.findall(r'```json\s*\n(.*?)\n```', agent_text, re.DOTALL)
    for block in reversed(json_blocks):
        try:
            obj = json.loads(block)
            if "task_id" in obj and "steps" in obj:
                return obj
        except json.JSONDecodeError:
            continue
    return None


def build_trajectory(
    task_id: str,
    strategy: str,
    constraint: str,
    domain: str,
    git_diff: dict,
    new_files: list[dict],
    validator: dict,
    agent_text: str,
    agent_json: dict | None,
    metadata: dict,
) -> dict:
    """Build a complete trajectory record combining all sources."""
    trajectory_id = f"{task_id}_agent_{strategy}"

    trajectory = {
        "task_id": task_id,
        "trajectory_id": trajectory_id,
        "domain": domain,
        "strategy": strategy,
        "constraint_profile": constraint,
        "timestamp": time.time(),

        # Ground truth from git
        "git_diff": {
            "num_files_changed": git_diff["num_files_changed"],
            "lines_added": git_diff["lines_added"],
            "lines_removed": git_diff["lines_removed"],
            "changed_files": git_diff["changed_files"],
            "file_diffs": git_diff["file_diffs"],
        },
        "new_files": new_files,

        # Ground truth from validator
        "validator": validator,
        "success": validator["passed"],

        # Agent's execution trace
        "agent_steps": [],
        "agent_text_length": len(agent_text),
        "agent_text": agent_text[:50000],  # Cap at 50K chars

        # Metadata
        "metadata": metadata,
    }

    # Use agent's JSON report if available (richer step data)
    if agent_json and "steps" in agent_json:
        trajectory["agent_steps"] = agent_json["steps"]
        trajectory["quality_score"] = agent_json.get("quality_score", 1.0 if validator["passed"] else 0.0)
        trajectory["failure_category"] = agent_json.get("failure_category", "")
    else:
        # Fall back to parsing agent text
        parsed_steps = parse_agent_text(agent_text)
        trajectory["agent_steps"] = parsed_steps
        trajectory["quality_score"] = 1.0 if validator["passed"] else 0.0
        trajectory["failure_category"] = "" if validator["passed"] else "unknown"

    return trajectory


def capture(
    worktree_path: str,
    task_id: str,
    strategy: str,
    constraint: str = "full",
    agent_text: str = "",
    output_path: str | None = None,
) -> dict:
    """Main capture function. Call after agent completes."""
    domain = task_id.split("_")[0] if "_" in task_id else "code"
    for prefix in ["code", "data", "file_ops", "docs", "config"]:
        if task_id.startswith(prefix):
            domain = prefix
            break

    print(f"Capturing trajectory for {task_id}/{strategy}...")

    # 1. Git diff (ground truth of what changed)
    print("  Collecting git diff...")
    git_diff = get_git_diff(worktree_path)
    print(f"    {git_diff['num_files_changed']} files, +{git_diff['lines_added']}/-{git_diff['lines_removed']} lines")

    # 2. New files
    new_files = get_new_files(worktree_path)
    if new_files:
        print(f"    {len(new_files)} new files created")

    # 3. Validator (ground truth of success)
    print("  Running validator...")
    validator = run_validator(worktree_path, task_id)
    print(f"    Result: {'PASS' if validator['passed'] else 'FAIL'}")
    if not validator["passed"]:
        print(f"    Output: {validator['output'][:200]}")

    # 4. Parse agent text
    agent_json = extract_json_report(agent_text) if agent_text else None
    if agent_json:
        print(f"    Found JSON report with {len(agent_json.get('steps', []))} steps")

    # 5. Build trajectory
    trajectory = build_trajectory(
        task_id=task_id,
        strategy=strategy,
        constraint=constraint,
        domain=domain,
        git_diff=git_diff,
        new_files=new_files,
        validator=validator,
        agent_text=agent_text,
        agent_json=agent_json,
        metadata={
            "worktree_path": worktree_path,
            "capture_time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        },
    )

    # 6. Save
    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(trajectory, f, indent=2, ensure_ascii=False)
        print(f"  Saved to {output_path}")

    return trajectory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--strategy", required=True)
    parser.add_argument("--constraint", default="full")
    parser.add_argument("--agent-output-file", help="File containing agent's return text")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    agent_text = ""
    if args.agent_output_file and os.path.exists(args.agent_output_file):
        with open(args.agent_output_file, "r", encoding="utf-8") as f:
            agent_text = f.read()

    capture(
        worktree_path=args.worktree,
        task_id=args.task,
        strategy=args.strategy,
        constraint=args.constraint,
        agent_text=agent_text,
        output_path=args.output,
    )


if __name__ == "__main__":
    main()
