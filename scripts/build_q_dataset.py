"""Build Q(s,a) training dataset from parsed SWE-agent trajectories.

Two training modes:
1. Pointwise: each (state, action) → P(success)
2. Pairwise: same instance, same step range, success_action vs fail_action → which is better

Enriched action features:
- action_type (one-hot)
- target_is_gold_file: whether the action targets a file in the gold patch
- target_is_python: whether target is a .py file
- command_length: length of the command
- has_reasoning: whether agent explained why
- reasoning_length: how long the reasoning is
- edit_line_count: for edit actions, how many lines changed
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


# ═══════════════════════════════════════════════════════════════════════
# Feature extraction
# ═══════════════════════════════════════════════════════════════════════

ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]

STATE_FEATURES = [
    "s_step", "s_num_searches", "s_num_reads", "s_num_edits",
    "s_num_writes", "s_num_validates", "s_num_commands", "s_num_thinks",
    "s_num_errors", "s_num_failed_searches",
    "s_repeated_action_count", "s_has_run_tests",
    "s_touched_correct_file", "s_correct_files_touched_count", "s_progress_ratio",
]

ACTION_FEATURES = [
    # one-hot
    *[f"a_{at}" for at in ACTION_TYPES],
    # enriched
    "a_target_is_gold_file",
    "a_target_is_python",
    "a_command_length",
    "a_has_reasoning",
    "a_reasoning_length",
    "a_edit_line_count",
]

OBS_FEATURES = [
    "obs_has_error", "obs_content_length", "obs_matches_found",
]

ALL_FEATURES = STATE_FEATURES + ACTION_FEATURES + OBS_FEATURES


def extract_features(transition: dict, gold_files: set[str]) -> dict:
    """Extract flat feature dict from a transition."""
    s = transition["state_before"]
    a = transition["action"]
    obs = transition["observation"]

    row = {}

    # State features
    row["s_step"] = s.get("step", 0)
    row["s_num_searches"] = s.get("num_searches", 0)
    row["s_num_reads"] = s.get("num_reads", 0)
    row["s_num_edits"] = s.get("num_edits", 0)
    row["s_num_writes"] = s.get("num_writes", 0)
    row["s_num_validates"] = s.get("num_validates", 0)
    row["s_num_commands"] = s.get("num_commands", 0)
    row["s_num_thinks"] = s.get("num_thinks", 0)
    row["s_num_errors"] = s.get("num_errors", 0)
    row["s_num_failed_searches"] = s.get("num_failed_searches", 0)
    row["s_repeated_action_count"] = s.get("repeated_action_count", 0)
    row["s_has_run_tests"] = int(s.get("has_run_tests", False))
    row["s_touched_correct_file"] = int(s.get("touched_correct_file", False))
    row["s_correct_files_touched_count"] = s.get("correct_files_touched_count", 0)
    row["s_progress_ratio"] = s.get("progress_ratio", 0.0)

    # Action one-hot
    atype = a.get("action_type", "run_command")
    for at in ACTION_TYPES:
        row[f"a_{at}"] = 1 if atype == at else 0

    # Enriched action features
    target = a.get("target", "")
    command = a.get("command", "")
    reasoning = a.get("reasoning", "")

    row["a_target_is_gold_file"] = int(any(gf in target for gf in gold_files)) if gold_files else 0
    row["a_target_is_python"] = int(target.endswith(".py"))
    row["a_command_length"] = len(command)
    row["a_has_reasoning"] = int(len(reasoning) > 10)
    row["a_reasoning_length"] = len(reasoning)

    # Edit-specific: estimate lines changed
    full_cmd = a.get("full_command", command)
    edit_match = re.search(r'edit\s+(\d+):(\d+)', full_cmd)
    if edit_match:
        row["a_edit_line_count"] = int(edit_match.group(2)) - int(edit_match.group(1)) + 1
    else:
        row["a_edit_line_count"] = 0

    # Observation features
    row["obs_has_error"] = int(obs.get("has_error", False))
    row["obs_content_length"] = min(obs.get("content_length", 0), 10000)  # cap
    row["obs_matches_found"] = obs.get("matches_found", 0)

    return row


# ═══════════════════════════════════════════════════════════════════════
# Build pointwise dataset
# ═══════════════════════════════════════════════════════════════════════

def build_pointwise(trajs: list[dict]) -> list[dict]:
    """Each (state, action) → final_success label."""
    rows = []
    for traj in trajs:
        gold_files = set(traj.get("gold_files", []))
        success = traj["final_success"]
        for t in traj["transitions"]:
            row = extract_features(t, gold_files)
            row["final_success"] = int(success)
            row["step_reward"] = t["reward"]["reward"]
            row["instance_id"] = traj["instance_id"]
            row["trajectory_id"] = f"{traj['instance_id']}_{traj['model']}"
            rows.append(row)
    return rows


# ═══════════════════════════════════════════════════════════════════════
# Build pairwise dataset
# ═══════════════════════════════════════════════════════════════════════

def build_pairwise(trajs: list[dict]) -> list[dict]:
    """For same instance, pair steps from success vs fail trajectories.

    At similar step indices, compare:
      (state_success, action_success) vs (state_fail, action_fail)
    Label: success_action is preferred (label=1)
    """
    # Group by instance
    by_instance: dict[str, dict[str, list]] = defaultdict(lambda: {"success": [], "fail": []})
    for traj in trajs:
        key = "success" if traj["final_success"] else "fail"
        by_instance[traj["instance_id"]][key].append(traj)

    pairs = []
    for instance_id, groups in by_instance.items():
        if not groups["success"] or not groups["fail"]:
            continue

        # For each success trajectory, pair with each fail trajectory
        for s_traj in groups["success"]:
            gold_files = set(s_traj.get("gold_files", []))
            for f_traj in groups["fail"]:
                # Pair steps at similar indices
                max_steps = min(len(s_traj["transitions"]), len(f_traj["transitions"]))
                for step_idx in range(0, max_steps, 3):  # sample every 3 steps to reduce size
                    s_trans = s_traj["transitions"][step_idx]
                    f_trans = f_traj["transitions"][step_idx]

                    s_feat = extract_features(s_trans, gold_files)
                    f_feat = extract_features(f_trans, gold_files)

                    pair = {
                        "instance_id": instance_id,
                        "step": step_idx,
                    }
                    # Winner features (from success trajectory)
                    for k, v in s_feat.items():
                        pair[f"w_{k}"] = v
                    # Loser features (from fail trajectory)
                    for k, v in f_feat.items():
                        pair[f"l_{k}"] = v

                    # Difference features: winner - loser (for LambdaRank-style)
                    for k in ALL_FEATURES:
                        pair[f"d_{k}"] = s_feat.get(k, 0) - f_feat.get(k, 0)

                    pair["label"] = 1  # winner is always the success-trajectory action
                    pairs.append(pair)

    return pairs


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/swebench/transitions.jsonl")
    parser.add_argument("--output-pointwise", default="data/swebench/pointwise.csv")
    parser.add_argument("--output-pairwise", default="data/swebench/pairwise.csv")
    args = parser.parse_args()

    print("Loading trajectories...")
    with open(args.input, encoding="utf-8") as f:
        trajs = [json.loads(l) for l in f if l.strip()]
    print(f"  {len(trajs)} trajectories loaded")

    # Pointwise
    print("\nBuilding pointwise dataset...")
    pw_rows = build_pointwise(trajs)
    print(f"  {len(pw_rows)} rows")

    pw_path = Path(args.output_pointwise)
    pw_path.parent.mkdir(parents=True, exist_ok=True)
    if pw_rows:
        keys = list(pw_rows[0].keys())
        with open(pw_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(pw_rows)
    print(f"  Saved to {pw_path}")

    # Pairwise
    print("\nBuilding pairwise dataset...")
    pair_rows = build_pairwise(trajs)
    print(f"  {len(pair_rows)} pairs")

    pair_path = Path(args.output_pairwise)
    if pair_rows:
        keys = list(pair_rows[0].keys())
        with open(pair_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(pair_rows)
    print(f"  Saved to {pair_path}")

    # Stats
    success_rows = sum(1 for r in pw_rows if r["final_success"])
    print(f"\nPointwise stats:")
    print(f"  Total: {len(pw_rows)}, Success: {success_rows} ({success_rows/len(pw_rows)*100:.1f}%)")
    print(f"  Features: {len(ALL_FEATURES)}")
    print(f"\nPairwise stats:")
    print(f"  Total pairs: {len(pair_rows)}")
    inst_with_pairs = len(set(r["instance_id"] for r in pair_rows))
    print(f"  Instances with pairs: {inst_with_pairs}")


if __name__ == "__main__":
    import argparse
    main()
