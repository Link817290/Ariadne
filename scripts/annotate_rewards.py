"""Post-hoc step-level reward annotation for trajectory data.

Reads trajectory JSONL and annotates each step with a reward score
based on heuristic rules:
  +1.0: Step that contributes to task success (reads correct file, fixes bug, passes validation)
   0.0: Neutral step (reading unrelated files, thinking)
  -1.0: Step that hurts (introduces bug, edits wrong file, repeats failed action)

Usage:
    python scripts/annotate_rewards.py data/raw/real_trajectories.jsonl data/raw/real_trajectories_annotated.jsonl
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def annotate_trajectory(steps: list[dict], final_result: dict) -> list[dict]:
    """Annotate steps with step_reward based on heuristics."""
    success = final_result.get("final_success", False)

    for i, step in enumerate(steps):
        reward = 0.0
        action_type = step.get("chosen_action", {}).get("action_type", "")
        obs_status = step.get("observation", {}).get("status", "")

        # Rule 1: Successful validation step in a successful trajectory
        if action_type == "validate" and obs_status == "success" and success:
            reward = 1.0

        # Rule 2: Failed validation in any trajectory
        elif action_type == "validate" and obs_status != "success":
            reward = -0.5

        # Rule 3: Reading files early is good (info gathering)
        elif action_type in ("read_file", "search", "read_doc") and i < len(steps) * 0.4:
            reward = 0.3 if obs_status == "success" else -0.2

        # Rule 4: Planning is mildly positive
        elif action_type in ("plan", "think"):
            reward = 0.2

        # Rule 5: Successful edit in a successful trajectory
        elif action_type in ("edit_file", "write_file") and success:
            reward = 0.8 if obs_status == "success" else -0.5

        # Rule 6: Successful edit in a failed trajectory (wrong fix)
        elif action_type in ("edit_file", "write_file") and not success:
            reward = -0.3

        # Rule 7: Repeated actions (same type consecutively)
        elif step.get("state", {}).get("repeated_action_count", 0) > 1:
            reward = -0.5

        # Rule 8: Running commands
        elif action_type == "run_command":
            reward = 0.3 if obs_status == "success" else -0.3

        # Rule 9: Failed steps in general
        elif obs_status != "success":
            reward = -0.3

        step["step_reward"] = round(reward, 2)

    return steps


def annotate_file(input_path: str, output_path: str):
    """Annotate all trajectories in a JSONL file."""
    records = []
    with open(input_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

    # Group by trajectory_id
    trajectories: dict[str, list[dict]] = {}
    final_results: dict[str, dict] = {}

    for r in records:
        traj_id = r.get("trajectory_id", "")
        if r.get("event_type") == "final_result":
            final_results[traj_id] = r
        else:
            if traj_id not in trajectories:
                trajectories[traj_id] = []
            trajectories[traj_id].append(r)

    # Annotate each trajectory
    annotated_records = []
    stats = {"total_steps": 0, "positive": 0, "negative": 0, "neutral": 0}

    for traj_id, steps in sorted(trajectories.items()):
        fr = final_results.get(traj_id, {"final_success": False})
        annotated_steps = annotate_trajectory(steps, fr)
        annotated_records.extend(annotated_steps)

        for s in annotated_steps:
            stats["total_steps"] += 1
            r = s.get("step_reward", 0)
            if r > 0:
                stats["positive"] += 1
            elif r < 0:
                stats["negative"] += 1
            else:
                stats["neutral"] += 1

        # Add final result unchanged
        if traj_id in final_results:
            annotated_records.append(final_results[traj_id])

    # Write output
    with open(output_path, "w", encoding="utf-8") as f:
        for r in annotated_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Annotated {stats['total_steps']} steps across {len(trajectories)} trajectories")
    print(f"  Positive (+): {stats['positive']}")
    print(f"  Neutral (0):  {stats['neutral']}")
    print(f"  Negative (-): {stats['negative']}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python annotate_rewards.py <input.jsonl> <output.jsonl>")
        sys.exit(1)
    annotate_file(sys.argv[1], sys.argv[2])
