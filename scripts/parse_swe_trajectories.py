"""Parse SWE-agent trajectories into structured (state, action, observation) transitions.

Converts nebius/SWE-agent-trajectories conversation logs into:
  [(s_t, a_t, o_t, r_t), ...] per trajectory

Usage:
    python scripts/parse_swe_trajectories.py --num-samples 1000 --output data/swebench/transitions.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


# ═══════════════════════════════════════════════════════════════════════
# Command parser: extract structured action from ai turn text
# ═══════════════════════════════════════════════════════════════════════

# SWE-agent command patterns
COMMAND_PATTERNS = [
    (r"^find_file\s+\"?(.+?)\"?(?:\s+(.+))?$", "search", "find_file"),
    (r"^search_dir\s+\"?(.+?)\"?(?:\s+(.+))?$", "search", "search_dir"),
    (r"^search_file\s+\"?(.+?)\"?(?:\s+(.+))?$", "search", "search_file"),
    (r"^open\s+(.+?)(?:\s+(\d+))?$", "read_file", "open"),
    (r"^goto\s+(\d+)", "read_file", "goto"),
    (r"^scroll_down", "read_file", "scroll_down"),
    (r"^scroll_up", "read_file", "scroll_up"),
    (r"^edit\s+(\d+):(\d+)", "edit_file", "edit"),
    (r"^create\s+(.+)", "write_file", "create"),
    (r"^submit", "finish", "submit"),
    (r"^python\s+-m\s+pytest", "validate", "pytest"),
    (r"^python\s+.+test", "validate", "run_test"),
    (r"^pytest", "validate", "pytest"),
    (r"^cd\s+", "run_command", "cd"),
    (r"^ls", "run_command", "ls"),
    (r"^cat\s+", "read_file", "cat"),
    (r"^grep\s+", "search", "grep"),
    (r"^git\s+", "run_command", "git"),
    (r"^pip\s+", "run_command", "pip"),
    (r"^python\s+", "run_command", "python"),
]


def parse_command(text: str) -> tuple[str, str, str]:
    """Parse a command string into (action_type, sub_command, target).

    Returns ("think", "", "") if no command found.
    """
    text = text.strip()
    for pattern, action_type, sub_cmd in COMMAND_PATTERNS:
        m = re.match(pattern, text, re.IGNORECASE)
        if m:
            target = m.group(1) if m.lastindex else ""
            return action_type, sub_cmd, target
    # Fallback: if it looks like a shell command
    if text and not text.startswith("#"):
        return "run_command", "other", text.split()[0] if text.split() else ""
    return "think", "", ""


def extract_commands_from_ai_turn(text: str) -> list[dict]:
    """Extract all commands from an AI turn's text.

    Commands are in code blocks: ```command``` or `command`
    """
    if not text:
        return [{"action_type": "think", "command": "", "sub_command": "", "target": "", "reasoning": ""}]

    # Extract ``` code blocks
    code_blocks = re.findall(r'```\n?(.*?)\n?```', text, re.DOTALL)
    if not code_blocks:
        # Try single backtick commands
        code_blocks = re.findall(r'`([^`\n]+)`', text)

    if not code_blocks:
        # No commands, pure thinking
        return [{"action_type": "think", "command": "", "sub_command": "", "target": "",
                 "reasoning": text[:500]}]

    actions = []
    # Everything before the first code block is reasoning
    first_block_pos = text.find('```')
    if first_block_pos == -1:
        first_block_pos = text.find('`')
    reasoning = text[:first_block_pos].strip() if first_block_pos > 0 else ""

    for block in code_blocks:
        # Take first line as the command
        cmd_line = block.strip().split("\n")[0].strip()
        action_type, sub_cmd, target = parse_command(cmd_line)
        actions.append({
            "action_type": action_type,
            "command": cmd_line[:200],
            "sub_command": sub_cmd,
            "target": target[:200],
            "reasoning": reasoning[:500],
            "full_command": block[:1000],
        })
        reasoning = ""  # Only first action gets the reasoning prefix

    return actions if actions else [{"action_type": "think", "command": "", "sub_command": "",
                                     "target": "", "reasoning": text[:500]}]


# ═══════════════════════════════════════════════════════════════════════
# Observation parser: extract info from user turn (environment response)
# ═══════════════════════════════════════════════════════════════════════

def parse_observation(text: str) -> dict:
    """Parse environment response from user turn."""
    if not text:
        return {"status": "success", "type": "empty", "summary": "", "has_error": False,
                "test_passed": None, "test_failed": None, "file_shown": "", "matches_found": 0}

    obs = {
        "status": "success",
        "type": "output",
        "summary": "",
        "has_error": False,
        "test_passed": None,
        "test_failed": None,
        "file_shown": "",
        "matches_found": 0,
        "content_length": len(text),
    }

    # Detect errors
    error_patterns = ["Traceback", "Error:", "error:", "No such file", "command not found",
                      "SyntaxError", "IndentationError", "No matches found"]
    for ep in error_patterns:
        if ep in text:
            obs["status"] = "failure"
            obs["has_error"] = True
            break

    # Detect file display
    file_match = re.search(r'\[File: ([^\]]+)', text)
    if file_match:
        obs["type"] = "file_content"
        obs["file_shown"] = file_match.group(1)

    # Detect search results
    match_count = re.search(r'Found (\d+) match', text)
    if match_count:
        obs["type"] = "search_result"
        obs["matches_found"] = int(match_count.group(1))

    if "No matches found" in text:
        obs["type"] = "search_result"
        obs["matches_found"] = 0

    # Detect test results
    pytest_match = re.search(r'(\d+) passed', text)
    if pytest_match:
        obs["test_passed"] = int(pytest_match.group(1))
        obs["type"] = "test_result"
    pytest_fail = re.search(r'(\d+) failed', text)
    if pytest_fail:
        obs["test_failed"] = int(pytest_fail.group(1))
        obs["type"] = "test_result"

    # Detect edit confirmation
    if "File updated" in text or "successfully" in text.lower():
        obs["type"] = "edit_confirm"

    # Summary: first 200 chars
    obs["summary"] = text[:200].replace("\n", " ")

    return obs


# ═══════════════════════════════════════════════════════════════════════
# State builder: accumulate state from action/observation history
# ═══════════════════════════════════════════════════════════════════════

def build_state(step_idx: int, history: list[dict], gold_files: set[str]) -> dict:
    """Build structured state from execution history.

    gold_files: set of files in the gold patch (for computing "touched correct file")
    """
    state = {
        "step": step_idx,
        "num_actions": step_idx,
        "num_searches": 0,
        "num_reads": 0,
        "num_edits": 0,
        "num_writes": 0,
        "num_validates": 0,
        "num_commands": 0,
        "num_thinks": 0,
        "num_errors": 0,
        "num_failed_searches": 0,
        "files_opened": [],
        "files_edited": [],
        "files_searched": 0,
        "last_action_type": "",
        "last_action_succeeded": True,
        "repeated_action_count": 0,
        "has_run_tests": False,
        "last_test_passed": None,
        "last_test_failed": None,
        "touched_correct_file": False,
        "correct_files_touched_count": 0,
        "progress_ratio": 0.0,  # fraction of gold files touched
    }

    files_opened = set()
    files_edited = set()
    last_atype = ""
    repeated = 0

    for h in history:
        atype = h.get("action_type", "")
        obs = h.get("observation", {})

        if atype == "search":
            state["num_searches"] += 1
            if obs.get("matches_found", 0) == 0 and obs.get("status") == "failure":
                state["num_failed_searches"] += 1
        elif atype == "read_file":
            state["num_reads"] += 1
            if obs.get("file_shown"):
                files_opened.add(obs["file_shown"])
        elif atype == "edit_file":
            state["num_edits"] += 1
            target = h.get("target", "")
            if target:
                files_edited.add(target)
        elif atype == "write_file":
            state["num_writes"] += 1
        elif atype == "validate":
            state["num_validates"] += 1
            state["has_run_tests"] = True
            if obs.get("test_passed") is not None:
                state["last_test_passed"] = obs["test_passed"]
            if obs.get("test_failed") is not None:
                state["last_test_failed"] = obs["test_failed"]
        elif atype == "run_command":
            state["num_commands"] += 1
        elif atype == "think":
            state["num_thinks"] += 1

        if obs.get("has_error"):
            state["num_errors"] += 1

        if atype == last_atype:
            repeated += 1
        else:
            repeated = 0
        last_atype = atype

    state["files_opened"] = sorted(files_opened)
    state["files_edited"] = sorted(files_edited)
    state["files_searched"] = state["num_searches"]
    state["last_action_type"] = last_atype
    state["repeated_action_count"] = repeated
    state["last_action_succeeded"] = not history[-1]["observation"].get("has_error", False) if history else True

    # Gold patch comparison
    if gold_files:
        touched = files_edited & gold_files
        state["touched_correct_file"] = len(touched) > 0
        state["correct_files_touched_count"] = len(touched)
        state["progress_ratio"] = len(touched) / len(gold_files) if gold_files else 0.0

    return state


# ═══════════════════════════════════════════════════════════════════════
# Reward computation
# ═══════════════════════════════════════════════════════════════════════

def compute_reward(action: dict, obs: dict, s_before: dict, s_after: dict,
                   is_final_success: bool, gold_files: set[str]) -> dict:
    """Compute step reward from state transition."""
    atype = action.get("action_type", "")
    reward = 0.0
    components = {}

    # 1. Error penalty
    if obs.get("has_error"):
        reward -= 0.3
        components["error_penalty"] = -0.3

    # 2. Correct file bonus
    target = action.get("target", "")
    if atype == "edit_file" and any(gf in target for gf in gold_files):
        reward += 0.5
        components["correct_file_edit"] = 0.5
    elif atype == "edit_file" and not any(gf in target for gf in gold_files):
        reward -= 0.2
        components["wrong_file_edit"] = -0.2

    # 3. Test result signal
    if atype == "validate":
        if obs.get("test_failed", 0) == 0 and obs.get("test_passed", 0) and obs.get("test_passed", 0) > 0:
            reward += 2.0
            components["tests_all_pass"] = 2.0
        elif obs.get("test_failed", 0) and obs.get("test_failed", 0) > 0:
            reward -= 0.5
            components["tests_failing"] = -0.5

    # 4. Progress bonus
    prog_before = s_before.get("progress_ratio", 0)
    prog_after = s_after.get("progress_ratio", 0)
    if prog_after > prog_before:
        delta = prog_after - prog_before
        reward += delta * 2.0
        components["progress_delta"] = delta * 2.0

    # 5. Repeated action penalty
    if s_after.get("repeated_action_count", 0) > 2:
        reward -= 0.3
        components["repeated_penalty"] = -0.3

    # 6. Search with no results
    if atype == "search" and obs.get("matches_found", 0) == 0:
        reward -= 0.1
        components["empty_search"] = -0.1

    # 7. Step cost
    cost_map = {"think": 0.01, "search": 0.02, "read_file": 0.01,
                "edit_file": 0.03, "write_file": 0.03, "validate": 0.02,
                "run_command": 0.02, "finish": 0.0}
    cost = cost_map.get(atype, 0.02)
    reward -= cost
    components["step_cost"] = -cost

    # 8. Final success bonus (only on submit step)
    if atype == "finish" and is_final_success:
        reward += 5.0
        components["success_bonus"] = 5.0

    return {
        "reward": round(reward, 4),
        "components": components,
    }


# ═══════════════════════════════════════════════════════════════════════
# Gold patch parser
# ═══════════════════════════════════════════════════════════════════════

def extract_gold_files(patch: str | None) -> set[str]:
    """Extract modified file paths from a git-format patch."""
    if not patch:
        return set()
    files = set()
    for line in patch.split("\n"):
        if line.startswith("--- a/") or line.startswith("+++ b/"):
            path = line[6:].strip()
            if path and path != "/dev/null":
                files.add(path)
    # Also try diff --git format
    for m in re.finditer(r'diff --git a/(.+?) b/', patch):
        files.add(m.group(1))
    return files


# ═══════════════════════════════════════════════════════════════════════
# Main trajectory parser
# ═══════════════════════════════════════════════════════════════════════

def parse_trajectory(sample: dict) -> dict:
    """Parse a single SWE-agent trajectory into structured transitions."""
    instance_id = sample["instance_id"]
    model = sample["model_name"]
    target = sample["target"]  # bool: success/failure
    trajectory = sample["trajectory"]
    patch = sample.get("generated_patch", "")

    gold_files = extract_gold_files(patch)

    # Pair up turns: (ai_turn, user_turn) = (action, observation)
    # Skip system turn (index 0) and first user turn (index 1, problem statement)
    problem_statement = ""
    transitions = []
    history = []

    i = 0
    while i < len(trajectory):
        turn = trajectory[i]
        role = turn.get("role", "")
        text = turn.get("text") or ""

        if role == "system":
            i += 1
            continue

        if role == "user" and not history:
            # First user turn = problem statement
            problem_statement = text[:2000]
            i += 1
            continue

        if role == "ai":
            # Extract actions from this turn
            actions = extract_commands_from_ai_turn(text)

            # Get the next user turn as observation
            obs_text = ""
            if i + 1 < len(trajectory) and trajectory[i + 1].get("role") == "user":
                obs_text = trajectory[i + 1].get("text") or ""
                i += 1  # skip the user turn

            obs = parse_observation(obs_text)

            # For each action in this turn
            for action in actions:
                step_idx = len(transitions)

                # State before
                s_before = build_state(step_idx, history, gold_files)

                # Record this step in history
                step_record = {
                    "action_type": action["action_type"],
                    "target": action.get("target", ""),
                    "observation": obs,
                }
                history.append(step_record)

                # State after
                s_after = build_state(step_idx + 1, history, gold_files)

                # Reward
                reward = compute_reward(action, obs, s_before, s_after, target, gold_files)

                transitions.append({
                    "step": step_idx,
                    "state_before": s_before,
                    "action": {
                        "action_type": action["action_type"],
                        "sub_command": action.get("sub_command", ""),
                        "command": action.get("command", ""),
                        "target": action.get("target", ""),
                        "reasoning": action.get("reasoning", ""),
                    },
                    "observation": {
                        "status": obs["status"],
                        "type": obs["type"],
                        "has_error": obs["has_error"],
                        "test_passed": obs.get("test_passed"),
                        "test_failed": obs.get("test_failed"),
                        "matches_found": obs.get("matches_found", 0),
                        "content_length": obs.get("content_length", 0),
                        "summary": obs["summary"][:300],
                    },
                    "state_after": s_after,
                    "reward": reward,
                })

        i += 1

    return {
        "instance_id": instance_id,
        "model": model,
        "final_success": target,
        "num_steps": len(transitions),
        "total_reward": round(sum(t["reward"]["reward"] for t in transitions), 4),
        "gold_files": sorted(gold_files),
        "num_gold_files": len(gold_files),
        "problem_statement_length": len(problem_statement),
        "transitions": transitions,
    }


# ═══════════════════════════════════════════════════════════════════════
# Flatten to tabular features for model training
# ═══════════════════════════════════════════════════════════════════════

STATE_FEATURES = [
    "step", "num_actions", "num_searches", "num_reads", "num_edits",
    "num_writes", "num_validates", "num_commands", "num_thinks",
    "num_errors", "num_failed_searches", "files_searched",
    "repeated_action_count", "has_run_tests",
    "touched_correct_file", "correct_files_touched_count", "progress_ratio",
]

ACTION_FEATURES = [
    "action_type",  # will be one-hot encoded
]

ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]


def flatten_transition(t: dict, final_success: bool) -> dict:
    """Flatten a transition into a flat dict for tabular training."""
    row = {}

    # State features
    s = t["state_before"]
    for f in STATE_FEATURES:
        val = s.get(f, 0)
        if isinstance(val, bool):
            val = int(val)
        elif isinstance(val, list):
            val = len(val)
        row[f"s_{f}"] = val

    # Action one-hot
    atype = t["action"]["action_type"]
    for at in ACTION_TYPES:
        row[f"a_{at}"] = 1 if atype == at else 0

    # Observation features
    obs = t["observation"]
    row["obs_has_error"] = int(obs.get("has_error", False))
    row["obs_content_length"] = obs.get("content_length", 0)
    row["obs_matches_found"] = obs.get("matches_found", 0)

    # Label
    row["final_success"] = int(final_success)

    # Reward
    row["step_reward"] = t["reward"]["reward"]

    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-samples", type=int, default=500)
    parser.add_argument("--output", type=str, default="data/swebench/transitions.jsonl")
    parser.add_argument("--output-tabular", type=str, default="data/swebench/tabular.csv")
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args()

    from datasets import load_dataset

    print(f"Loading SWE-agent trajectories (streaming, {args.num_samples} samples)...")
    ds = load_dataset("nebius/SWE-agent-trajectories", split="train", streaming=True)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tabular_path = Path(args.output_tabular)
    tabular_path.parent.mkdir(parents=True, exist_ok=True)

    total = 0
    success_count = 0
    fail_count = 0
    total_steps = 0
    all_tabular_rows = []

    with open(output_path, "w", encoding="utf-8") as f_out:
        for i, sample in enumerate(ds):
            if i >= args.num_samples:
                break

            parsed = parse_trajectory(sample)
            f_out.write(json.dumps(parsed, ensure_ascii=False) + "\n")

            total += 1
            total_steps += parsed["num_steps"]
            if parsed["final_success"]:
                success_count += 1
            else:
                fail_count += 1

            # Flatten for tabular
            for t in parsed["transitions"]:
                row = flatten_transition(t, parsed["final_success"])
                row["instance_id"] = parsed["instance_id"]
                row["trajectory_id"] = f"{parsed['instance_id']}_{parsed['model']}"
                all_tabular_rows.append(row)

            if (i + 1) % 100 == 0:
                print(f"  Processed {i+1}/{args.num_samples} "
                      f"(success={success_count}, fail={fail_count}, steps={total_steps})")

    # Write tabular CSV
    if all_tabular_rows:
        import csv
        keys = list(all_tabular_rows[0].keys())
        with open(tabular_path, "w", newline="", encoding="utf-8") as f_csv:
            writer = csv.DictWriter(f_csv, fieldnames=keys)
            writer.writeheader()
            writer.writerows(all_tabular_rows)

    print(f"\nDone!")
    print(f"  Trajectories: {total} (success={success_count}, fail={fail_count})")
    print(f"  Total steps: {total_steps}")
    print(f"  Avg steps/trajectory: {total_steps/total:.1f}")
    print(f"  Tabular rows: {len(all_tabular_rows)}")
    print(f"  Output: {output_path}")
    print(f"  Tabular: {tabular_path}")


if __name__ == "__main__":
    main()
