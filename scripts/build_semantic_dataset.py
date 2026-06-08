"""Build Q(s,a) dataset with semantic embeddings, NO gold-answer features.

Features:
  State:
    - Statistical: step count, error count, edit count, etc. (no gold_file features)
    - Semantic: embedding of cumulative reasoning context
  Action:
    - Type one-hot
    - Semantic: embedding of (command + reasoning)
  Observation:
    - Statistical: has_error, content_length
    - Semantic: embedding of observation summary

All features are things the agent can actually observe at inference time.
No gold_file, no gold_patch, no ground-truth knowledge.

Usage:
    python scripts/build_semantic_dataset.py --num-samples 5000 --output data/swebench/semantic
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

# Lazy-load heavy dependencies
_encoder = None
def get_encoder():
    global _encoder
    if _encoder is None:
        from sentence_transformers import SentenceTransformer
        _encoder = SentenceTransformer("all-MiniLM-L6-v2")
    return _encoder


EMB_DIM = 384
ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]


# ═══════════════════════════════════════════════════════════════════════
# Text extraction from SWE-agent trajectory turns
# ═══════════════════════════════════════════════════════════════════════

def extract_action_text(ai_text: str) -> tuple[str, str, str]:
    """Extract (action_type, command, reasoning) from AI turn text."""
    if not ai_text:
        return "think", "", ""

    code_blocks = re.findall(r'```\n?(.*?)\n?```', ai_text, re.DOTALL)
    if not code_blocks:
        code_blocks = re.findall(r'`([^`\n]+)`', ai_text)

    if not code_blocks:
        return "think", "", ai_text[:500]

    cmd = code_blocks[0].strip().split("\n")[0].strip()
    first_block_pos = ai_text.find('```')
    if first_block_pos == -1:
        first_block_pos = ai_text.find('`')
    reasoning = ai_text[:first_block_pos].strip() if first_block_pos > 0 else ""

    # Classify action type
    action_type = "run_command"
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

    return action_type, cmd[:300], reasoning[:500]


def extract_observation_text(user_text: str) -> tuple[bool, str]:
    """Extract (has_error, summary) from user turn text."""
    if not user_text:
        return False, ""
    has_error = any(p in user_text for p in [
        "Traceback", "Error:", "error:", "No such file",
        "SyntaxError", "No matches found", "command not found"
    ])
    return has_error, user_text[:500]


# ═══════════════════════════════════════════════════════════════════════
# Parse trajectory into structured steps
# ═══════════════════════════════════════════════════════════════════════

def parse_turns(trajectory: list[dict]) -> list[dict]:
    """Parse alternating (ai, user) turns into step dicts."""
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
            problem_text = text[:2000]
            i += 1
            continue

        if role == "ai":
            action_type, command, reasoning = extract_action_text(text)
            obs_text = ""
            obs_error = False
            if i + 1 < len(trajectory) and trajectory[i + 1].get("role") == "user":
                obs_error, obs_text = extract_observation_text(trajectory[i + 1].get("text") or "")
                i += 1

            steps.append({
                "action_type": action_type,
                "command": command,
                "reasoning": reasoning,
                "obs_error": obs_error,
                "obs_text": obs_text,
                "full_ai_text": text[:1000],
            })
        i += 1

    return steps, problem_text


# ═══════════════════════════════════════════════════════════════════════
# Feature builder: statistical + semantic
# ═══════════════════════════════════════════════════════════════════════

def build_statistical_features(step_idx: int, history: list[dict]) -> dict:
    """Build statistical state features from execution history.
    NO gold-answer features — only what agent can observe.
    """
    f = {
        "step": step_idx,
        "num_searches": 0,
        "num_reads": 0,
        "num_edits": 0,
        "num_writes": 0,
        "num_validates": 0,
        "num_commands": 0,
        "num_thinks": 0,
        "num_errors": 0,
        "repeated_action_count": 0,
        "error_ratio": 0.0,
        "has_validated": 0,
        "steps_since_last_edit": 0,
        "steps_since_last_error": 999,
    }

    last_atype = ""
    repeated = 0
    last_edit_step = -1
    last_error_step = -1

    for i, h in enumerate(history):
        atype = h["action_type"]
        if atype == "search": f["num_searches"] += 1
        elif atype == "read_file": f["num_reads"] += 1
        elif atype == "edit_file":
            f["num_edits"] += 1
            last_edit_step = i
        elif atype == "write_file": f["num_writes"] += 1
        elif atype == "validate":
            f["num_validates"] += 1
            f["has_validated"] = 1
        elif atype == "run_command": f["num_commands"] += 1
        elif atype == "think": f["num_thinks"] += 1

        if h.get("obs_error"):
            f["num_errors"] += 1
            last_error_step = i

        if atype == last_atype:
            repeated += 1
        else:
            repeated = 0
        last_atype = atype

    f["repeated_action_count"] = repeated
    total = len(history)
    f["error_ratio"] = f["num_errors"] / total if total > 0 else 0.0
    f["steps_since_last_edit"] = step_idx - last_edit_step if last_edit_step >= 0 else step_idx
    f["steps_since_last_error"] = step_idx - last_error_step if last_error_step >= 0 else 999

    return f


def build_semantic_texts(step_idx: int, history: list[dict], current_step: dict, problem_text: str) -> dict:
    """Build text strings for embedding.

    Returns dict of text fields to embed:
      - context: cumulative reasoning chain (what the agent has thought so far)
      - action: current command + reasoning
      - observation: what happened after acting
      - problem: the original issue (constant across steps)
    """
    # Context: last 3 reasoning snippets
    recent_reasoning = [h["reasoning"] for h in history[-3:] if h.get("reasoning")]
    context_text = " ".join(recent_reasoning)[-500:] if recent_reasoning else "starting"

    # Action: what the agent is doing now
    action_text = f"{current_step['action_type']}: {current_step.get('command', '')} {current_step.get('reasoning', '')}"[:500]

    # Observation: what happened
    obs_text = current_step.get("obs_text", "")[:500]

    return {
        "context_text": context_text,
        "action_text": action_text,
        "obs_text": obs_text,
        "problem_text": problem_text[:500],
    }


# ═══════════════════════════════════════════════════════════════════════
# Main pipeline: parse → embed → save
# ═══════════════════════════════════════════════════════════════════════

def process_trajectories(num_samples: int, output_dir: str):
    from datasets import load_dataset

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print(f"Loading {num_samples} trajectories...")
    ds = load_dataset("nebius/SWE-agent-trajectories", split="train", streaming=True)

    encoder = get_encoder()

    # Collect all texts for batch encoding
    all_samples = []
    all_texts_context = []
    all_texts_action = []
    all_texts_obs = []
    all_texts_problem = []
    all_stat_features = []
    all_labels = []
    all_meta = []

    total = 0
    success_count = 0

    for sample_idx, sample in enumerate(ds):
        if sample_idx >= num_samples:
            break

        instance_id = sample["instance_id"]
        model_name = sample["model_name"]
        target = sample["target"]
        trajectory = sample["trajectory"]

        steps, problem_text = parse_turns(trajectory)
        if not steps:
            continue

        total += 1
        if target:
            success_count += 1

        for step_idx, step in enumerate(steps):
            stat_feat = build_statistical_features(step_idx, steps[:step_idx])
            sem_texts = build_semantic_texts(step_idx, steps[:step_idx], step, problem_text)

            # Action one-hot
            action_onehot = {f"a_{at}": (1 if step["action_type"] == at else 0) for at in ACTION_TYPES}

            # Observation stats (no gold info)
            obs_stats = {
                "obs_has_error": int(step.get("obs_error", False)),
                "obs_text_length": len(step.get("obs_text", "")),
            }

            all_texts_context.append(sem_texts["context_text"])
            all_texts_action.append(sem_texts["action_text"])
            all_texts_obs.append(sem_texts["obs_text"])
            all_texts_problem.append(sem_texts["problem_text"])
            all_stat_features.append({**stat_feat, **action_onehot, **obs_stats})
            all_labels.append(int(target))
            all_meta.append({
                "instance_id": instance_id,
                "model": model_name,
                "step": step_idx,
                "trajectory_id": f"{instance_id}_{model_name}",
            })

        if (sample_idx + 1) % 500 == 0:
            print(f"  Parsed {sample_idx + 1}/{num_samples} "
                  f"(success={success_count}, steps={len(all_labels)})")

    print(f"\nTotal: {total} trajectories, {len(all_labels)} steps")
    print(f"Success rate: {success_count/total:.3f}")

    # Batch encode all texts
    print(f"\nEncoding {len(all_labels)} × 4 text fields...")
    batch_size = 512

    print("  Encoding context...")
    emb_context = encoder.encode(all_texts_context, batch_size=batch_size, show_progress_bar=True)
    print("  Encoding action...")
    emb_action = encoder.encode(all_texts_action, batch_size=batch_size, show_progress_bar=True)
    print("  Encoding observation...")
    emb_obs = encoder.encode(all_texts_obs, batch_size=batch_size, show_progress_bar=True)
    print("  Encoding problem...")
    # Problem text is same across steps of same trajectory, but encode per-step for simplicity
    emb_problem = encoder.encode(all_texts_problem, batch_size=batch_size, show_progress_bar=True)

    # Save as numpy arrays
    print(f"\nSaving to {output_dir}/...")

    np.save(output_path / "emb_context.npy", emb_context.astype(np.float16))
    np.save(output_path / "emb_action.npy", emb_action.astype(np.float16))
    np.save(output_path / "emb_obs.npy", emb_obs.astype(np.float16))
    np.save(output_path / "emb_problem.npy", emb_problem.astype(np.float16))

    # Save statistical features as CSV
    stat_keys = list(all_stat_features[0].keys())
    with open(output_path / "features.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=stat_keys + ["final_success", "instance_id", "trajectory_id", "step_idx"])
        writer.writeheader()
        for i in range(len(all_labels)):
            row = {**all_stat_features[i],
                   "final_success": all_labels[i],
                   "instance_id": all_meta[i]["instance_id"],
                   "trajectory_id": all_meta[i]["trajectory_id"],
                   "step_idx": all_meta[i]["step"]}
            writer.writerow(row)

    np.save(output_path / "labels.npy", np.array(all_labels, dtype=np.int8))

    print(f"\nSaved:")
    print(f"  emb_context.npy: {emb_context.shape}")
    print(f"  emb_action.npy:  {emb_action.shape}")
    print(f"  emb_obs.npy:     {emb_obs.shape}")
    print(f"  emb_problem.npy: {emb_problem.shape}")
    print(f"  features.csv:    {len(all_labels)} rows × {len(stat_keys)} features")
    print(f"  labels.npy:      {len(all_labels)} labels")
    print(f"  Success rate:    {sum(all_labels)/len(all_labels):.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-samples", type=int, default=5000)
    parser.add_argument("--output", type=str, default="data/swebench/semantic")
    args = parser.parse_args()
    process_trajectories(args.num_samples, args.output)
