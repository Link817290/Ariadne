"""Convert agent execution reports to trajectory JSONL format.

Agent reports are JSON with this structure:
{
  "task_id": "code_001",
  "trajectory_id": "code_001_agent_methodical",
  "domain": "code",
  "success": true/false,
  "quality_score": 0.0-1.0,
  "steps": [
    {
      "action_type": "read_file",
      "target": "buggy.py",
      "description": "Read the buggy file to understand the code",
      "status": "success",
      "candidates_considered": ["read_file buggy.py", "run validate.py", "edit buggy.py"],
      "observation": "Found 3 bugs: off-by-one, wrong divisor, wrong comparison"
    },
    ...
  ]
}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.schema import ActionType

# Map free-text action types to our taxonomy
ACTION_TYPE_MAP = {
    "read_file": "read_file", "read": "read_file",
    "write_file": "write_file", "write": "write_file", "create": "write_file",
    "edit_file": "edit_file", "edit": "edit_file", "fix": "edit_file", "patch": "edit_file",
    "run_command": "run_command", "run": "run_command", "execute": "run_command", "bash": "run_command",
    "search": "search", "grep": "search", "find": "search", "glob": "search",
    "think": "think", "analyze": "think", "reason": "think",
    "plan": "plan",
    "validate": "validate", "test": "validate", "verify": "validate",
    "debug": "debug",
    "retry": "retry",
    "finish": "finish",
}

TARGET_TYPE_MAP = {
    "read_file": "file", "write_file": "file", "edit_file": "file",
    "run_command": "shell", "search": "codebase", "think": "thought",
    "plan": "plan", "validate": "output", "debug": "error",
    "retry": "previous", "finish": "task",
}

ACTION_COSTS = {
    "think": 0.01, "plan": 0.02, "search": 0.05,
    "read_file": 0.02, "write_file": 0.04, "edit_file": 0.03,
    "run_command": 0.06, "validate": 0.03, "debug": 0.05,
    "retry": 0.06, "finish": 0.01,
}

ACTION_RISKS = {
    "think": 0.0, "plan": 0.0, "search": 0.02,
    "read_file": 0.01, "write_file": 0.15, "edit_file": 0.10,
    "run_command": 0.20, "validate": 0.02, "debug": 0.05,
    "retry": 0.15, "finish": 0.0,
}


def normalize_action_type(raw: str) -> str:
    raw = raw.lower().strip()
    return ACTION_TYPE_MAP.get(raw, raw)


def build_state(step_idx: int, steps_so_far: list[dict]) -> dict:
    """Build state from execution history."""
    state = {
        "num_tool_calls": step_idx,
        "num_failed_tool_calls": sum(1 for s in steps_so_far if s.get("status") != "success"),
        "num_file_reads": sum(1 for s in steps_so_far if normalize_action_type(s.get("action_type", "")) == "read_file"),
        "num_file_writes": sum(1 for s in steps_so_far if normalize_action_type(s.get("action_type", "")) in ("write_file", "edit_file")),
        "num_commands": sum(1 for s in steps_so_far if normalize_action_type(s.get("action_type", "")) == "run_command"),
        "num_browser_actions": 0,
        "num_llm_calls": sum(1 for s in steps_so_far if normalize_action_type(s.get("action_type", "")) in ("think", "plan", "search", "read_file")),
        "num_validations": sum(1 for s in steps_so_far if normalize_action_type(s.get("action_type", "")) == "validate"),
        "has_plan": any(normalize_action_type(s.get("action_type", "")) == "plan" for s in steps_so_far),
        "has_observation": True,
        "has_artifact": any(normalize_action_type(s.get("action_type", "")) in ("write_file", "edit_file") for s in steps_so_far),
        "has_error": any(s.get("status") != "success" for s in steps_so_far),
        "validation_passed_so_far": any(
            normalize_action_type(s.get("action_type", "")) == "validate" and s.get("status") == "success"
            for s in steps_so_far
        ),
        "repeated_action_count": 0,
        "last_action_type": normalize_action_type(steps_so_far[-1]["action_type"]) if steps_so_far else "",
        "last_error_type": "",
        "progress_score": min(1.0, step_idx * 0.1),
        "uncertainty_score": max(0.0, 0.7 - step_idx * 0.08),
        "risk_score": 0.0,
        "cost_so_far": 0.0,
    }

    # Calculate repeated actions
    if len(steps_so_far) >= 2:
        last = normalize_action_type(steps_so_far[-1].get("action_type", ""))
        count = 0
        for s in reversed(steps_so_far[:-1]):
            if normalize_action_type(s.get("action_type", "")) == last:
                count += 1
            else:
                break
        state["repeated_action_count"] = count

    # Cost
    for s in steps_so_far:
        at = normalize_action_type(s.get("action_type", ""))
        state["cost_so_far"] += ACTION_COSTS.get(at, 0.05)

    # Risk
    for s in steps_so_far:
        at = normalize_action_type(s.get("action_type", ""))
        state["risk_score"] = min(1.0, state["risk_score"] + ACTION_RISKS.get(at, 0.0) * 0.3)

    # Error info
    for s in reversed(steps_so_far):
        if s.get("status") != "success":
            state["last_error_type"] = s.get("error_type", "execution_error")
            break

    return state


def build_candidates(step: dict) -> list[dict]:
    """Build candidate action list from step data."""
    chosen_type = normalize_action_type(step.get("action_type", ""))
    candidates = [{
        "action_id": "a",
        "action_type": chosen_type,
        "target_type": TARGET_TYPE_MAP.get(chosen_type, ""),
        "target": step.get("target", ""),
        "estimated_cost": ACTION_COSTS.get(chosen_type, 0.05),
        "estimated_risk": ACTION_RISKS.get(chosen_type, 0.05),
        "expected_info_gain": 0.5,
        "is_destructive": chosen_type in ("write_file", "edit_file", "run_command"),
        "requires_external_call": False,
        "requires_user_input": False,
    }]

    # Add alternatives the agent considered
    for i, alt in enumerate(step.get("candidates_considered", [])):
        alt_parts = alt.strip().split(maxsplit=1)
        alt_type = normalize_action_type(alt_parts[0]) if alt_parts else "think"
        alt_target = alt_parts[1] if len(alt_parts) > 1 else ""
        if alt_type == chosen_type and alt_target == step.get("target", ""):
            continue  # skip duplicate of chosen
        candidates.append({
            "action_id": chr(ord("b") + i),
            "action_type": alt_type,
            "target_type": TARGET_TYPE_MAP.get(alt_type, ""),
            "target": alt_target,
            "estimated_cost": ACTION_COSTS.get(alt_type, 0.05),
            "estimated_risk": ACTION_RISKS.get(alt_type, 0.05),
            "expected_info_gain": 0.4,
            "is_destructive": alt_type in ("write_file", "edit_file", "run_command"),
            "requires_external_call": False,
            "requires_user_input": False,
        })

    return candidates


def convert_report(report: dict) -> list[dict]:
    """Convert an agent execution report to trajectory JSONL records."""
    records = []
    steps = report.get("steps", [])

    for i, step in enumerate(steps):
        state = build_state(i, steps[:i])
        candidates = build_candidates(step)

        record = {
            "task_id": report["task_id"],
            "trajectory_id": report["trajectory_id"],
            "domain": report.get("domain", "code"),
            "step": i,
            "state": state,
            "candidate_actions": candidates,
            "chosen_action": candidates[0],
            "observation": {
                "status": step.get("status", "success"),
                "summary": step.get("observation", ""),
                "error_type": step.get("error_type", ""),
                "output_size": len(step.get("observation", "")),
            },
            "final_success": None,
            "event_type": "step",
            # New fields (ReAct/AgentPRM inspired)
            "reasoning": step.get("reasoning", ""),
            "step_reward": step.get("step_reward", 0.0),
            "input_context": step.get("input_context", ""),
            "output_raw": step.get("output_raw", ""),
        }
        records.append(record)

    # Final result
    records.append({
        "task_id": report["task_id"],
        "trajectory_id": report["trajectory_id"],
        "domain": report.get("domain", "code"),
        "event_type": "final_result",
        "final_success": report.get("success", False),
        "quality_score": report.get("quality_score", 0.0),
        "human_accepted": report.get("success", False),
        "total_cost": sum(ACTION_COSTS.get(normalize_action_type(s.get("action_type", "")), 0.05) for s in steps),
        "total_steps": len(steps),
        "total_failed_tool_calls": sum(1 for s in steps if s.get("status") != "success"),
        "failure_source": report.get("failure_source", "natural"),
        # New fields
        "strategy": report.get("strategy", ""),
        "constraint_profile": report.get("constraint_profile", "full"),
        "test_suite_passed": report.get("success", False),
        "failure_category": report.get("failure_category", ""),
    })

    return records


def process_reports(reports_dir: str, output_path: str):
    """Process all report JSON files and write trajectory JSONL."""
    reports_dir = Path(reports_dir)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    all_records = []
    for f in sorted(reports_dir.glob("*.json")):
        with open(f, "r", encoding="utf-8") as fh:
            report = json.load(fh)
        records = convert_report(report)
        all_records.extend(records)
        success = report.get("success", False)
        print(f"  {f.name}: {len(report.get('steps', []))} steps, {'PASS' if success else 'FAIL'}")

    with open(output_path, "w", encoding="utf-8") as fh:
        for r in all_records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\nWrote {len(all_records)} records to {output_path}")
    return all_records


if __name__ == "__main__":
    reports_dir = sys.argv[1] if len(sys.argv) > 1 else "data/real_reports"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "data/raw/real_trajectories.jsonl"
    process_reports(reports_dir, output_path)
