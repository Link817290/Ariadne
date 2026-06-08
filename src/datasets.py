"""Load trajectory JSONL files and convert to tabular training samples."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .state_encoder import encode_state_action, FEATURE_NAMES


def load_trajectories(jsonl_path: str | Path) -> list[dict]:
    """Load all records from a trajectory JSONL file."""
    records = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def build_step_samples(records: list[dict]) -> pd.DataFrame:
    """Convert trajectory records into a flat DataFrame for training.

    Each row = one (state, chosen_action) pair with final_success label.
    Also expands candidate actions so unchosen actions get the same label context.
    """
    # First pass: collect final results
    final_results: dict[str, dict] = {}
    for r in records:
        if r.get("event_type") == "final_result":
            final_results[r["trajectory_id"]] = r

    rows = []
    for r in records:
        if r.get("event_type") == "final_result":
            continue

        traj_id = r["trajectory_id"]
        fr = final_results.get(traj_id)
        if fr is None:
            continue

        final_success = fr["final_success"]
        quality_score = fr.get("quality_score", float(final_success))
        total_cost = fr.get("total_cost", 0.0)

        # Chosen action sample
        state = r.get("state", {})
        chosen = r.get("chosen_action", {})
        step = r.get("step", 0)

        features = encode_state_action(state, chosen, step)
        row = {
            "task_id": r["task_id"],
            "trajectory_id": traj_id,
            "domain": r.get("domain", ""),
            "step": step,
            "action_type": chosen.get("action_type", ""),
            "is_chosen": True,
            "final_success": int(final_success),
            "quality_score": quality_score,
            "total_cost": total_cost,
        }
        for i, name in enumerate(FEATURE_NAMES):
            row[name] = features[i]
        rows.append(row)

        # Unchosen candidate actions (negative/counterfactual samples for ranking)
        for cand in r.get("candidate_actions", []):
            if cand.get("action_id") == chosen.get("action_id"):
                continue
            features_c = encode_state_action(state, cand, step)
            row_c = {
                "task_id": r["task_id"],
                "trajectory_id": traj_id,
                "domain": r.get("domain", ""),
                "step": step,
                "action_type": cand.get("action_type", ""),
                "is_chosen": False,
                "final_success": int(final_success),
                "quality_score": quality_score,
                "total_cost": total_cost,
            }
            for i, name in enumerate(FEATURE_NAMES):
                row_c[name] = features_c[i]
            rows.append(row_c)

    return pd.DataFrame(rows)


def build_dataset_from_dir(data_dir: str | Path) -> pd.DataFrame:
    """Load all .jsonl files from a directory and build combined dataset."""
    data_dir = Path(data_dir)
    all_records = []
    for jsonl_file in sorted(data_dir.glob("*.jsonl")):
        all_records.extend(load_trajectories(jsonl_file))
    return build_step_samples(all_records)
