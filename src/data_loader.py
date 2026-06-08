"""Load and parse SWE-agent trajectories from HuggingFace or local JSONL.

Converts raw conversation logs into structured (state, action, observation) transitions.
This is the shared data layer used by all scoring components.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


def parse_command(ai_text: str) -> tuple[str, str, str]:
    """Extract (action_type, command, reasoning) from AI turn text."""
    if not ai_text:
        return "think", "", ""

    code_blocks = re.findall(r'```\n?(.*?)\n?```', ai_text, re.DOTALL)
    if not code_blocks:
        code_blocks = re.findall(r'`([^`\n]+)`', ai_text)

    if not code_blocks:
        return "think", "", ai_text[:500]

    cmd = code_blocks[0].strip().split("\n")[0].strip()
    first_pos = ai_text.find('```')
    if first_pos == -1:
        first_pos = ai_text.find('`')
    reasoning = ai_text[:first_pos].strip() if first_pos > 0 else ""

    cmd_lower = cmd.lower()
    if any(cmd_lower.startswith(p) for p in ["find_file", "search_dir", "search_file", "grep"]):
        action_type = "search"
    elif any(cmd_lower.startswith(p) for p in ["open ", "goto ", "scroll_", "cat "]):
        action_type = "read_file"
    elif cmd_lower.startswith("edit "):
        action_type = "edit_file"
    elif cmd_lower.startswith("create "):
        action_type = "write_file"
    elif cmd_lower.startswith("submit"):
        action_type = "finish"
    elif any(cmd_lower.startswith(p) for p in ["python -m pytest", "pytest"]):
        action_type = "validate"
    else:
        action_type = "run_command"

    return action_type, cmd[:300], reasoning[:500]


def parse_observation(user_text: str) -> dict:
    """Extract structured info from environment response."""
    if not user_text:
        return {"has_error": False, "summary": "", "length": 0, "matches": 0}

    has_error = any(p in user_text for p in [
        "Traceback", "Error:", "error:", "No such file",
        "SyntaxError", "No matches found", "command not found",
    ])
    matches = 0
    m = re.search(r'Found (\d+) match', user_text)
    if m:
        matches = int(m.group(1))

    return {
        "has_error": has_error,
        "summary": user_text[:500],
        "length": len(user_text),
        "matches": matches,
    }


def parse_trajectory(sample: dict) -> dict | None:
    """Parse a single HuggingFace SWE-agent trajectory into structured format."""
    trajectory = sample.get("trajectory", [])
    if not trajectory:
        return None

    steps = []
    problem_text = ""

    i = 0
    while i < len(trajectory):
        turn = trajectory[i]
        role = turn.get("role", "")
        text = turn.get("text") or ""

        if role == "system":
            i += 1
            continue
        if role == "user" and not steps and not problem_text:
            problem_text = text[:3000]
            i += 1
            continue

        if role == "ai":
            action_type, command, reasoning = parse_command(text)
            obs_text = ""
            if i + 1 < len(trajectory) and trajectory[i + 1].get("role") == "user":
                obs_text = trajectory[i + 1].get("text") or ""
                i += 1

            obs = parse_observation(obs_text)
            steps.append({
                "action_type": action_type,
                "command": command,
                "reasoning": reasoning,
                "observation": obs,
            })
        i += 1

    if not steps:
        return None

    patch = sample.get("generated_patch") or ""
    gold_files = set()
    for line in patch.split("\n"):
        if line.startswith("--- a/") or line.startswith("+++ b/"):
            p = line[6:].strip()
            if p and p != "/dev/null":
                gold_files.add(p)
    for m in re.finditer(r'diff --git a/(.+?) b/', patch):
        gold_files.add(m.group(1))

    return {
        "instance_id": sample["instance_id"],
        "model": sample["model_name"],
        "final_success": sample["target"],
        "steps": steps,
        "problem_text": problem_text,
        "gold_files": sorted(gold_files),
        "num_steps": len(steps),
    }


def load_from_huggingface(num_samples: int = 5000) -> list[dict]:
    """Stream trajectories from HuggingFace and parse them."""
    from datasets import load_dataset
    ds = load_dataset("nebius/SWE-agent-trajectories", split="train", streaming=True)

    trajs = []
    for i, sample in enumerate(ds):
        if i >= num_samples:
            break
        parsed = parse_trajectory(sample)
        if parsed:
            trajs.append(parsed)
        if (i + 1) % 1000 == 0:
            success = sum(1 for t in trajs if t["final_success"])
            print(f"  Parsed {i+1}/{num_samples} ({success} success, {len(trajs)-success} fail)")

    return trajs


def load_from_jsonl(path: str, max_lines: int = 0) -> list[dict]:
    """Load pre-parsed trajectories from JSONL file."""
    trajs = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if max_lines and i >= max_lines:
                break
            if line.strip():
                trajs.append(json.loads(line))
    return trajs


def save_to_jsonl(trajs: list[dict], path: str):
    """Save parsed trajectories to JSONL."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for t in trajs:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
