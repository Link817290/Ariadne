"""Build content-aware state transition features.

Captures WHAT the agent read/edited/searched, not just THAT it did.

State at each step includes:
  - Knowledge state: which files opened, what search queries matched
  - Code state: cumulative edits (which files, how many lines)
  - Observation state: what the agent learned from last action
  - Information flow: does current action USE info from previous observations?

Key features:
  - target_file_name: hash of the file being operated on
  - file_revisit: is this file being opened/edited again?
  - search_found_relevant: did search find results?
  - edit_after_read_same_file: editing a file that was previously read (good pattern)
  - edit_without_read: editing a file never read (risky)
  - error_on_same_file: got error on this file before?
  - observation_length_trend: are observations getting shorter/longer?
  - unique_files_touched: breadth of exploration
  - depth_on_current_file: how many actions on this same file
"""

from __future__ import annotations

import json
import re
import hashlib
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score


ACTION_TYPES = ["think", "search", "read_file", "edit_file", "write_file",
                "validate", "run_command", "finish"]


def extract_target_file(command: str, action_type: str) -> str:
    """Extract target filename from a command string."""
    if not command:
        return ""
    cmd = command.strip()

    # open <file>
    m = re.match(r"open\s+(.+?)(?:\s+\d+)?$", cmd)
    if m: return m.group(1).strip()

    # edit <line>:<line> — target is the currently open file (from context)
    if cmd.startswith("edit "): return "__current_file__"

    # find_file "X" dir
    m = re.match(r'find_file\s+"?([^"]+)"?', cmd)
    if m: return m.group(1).strip()

    # search_dir/search_file "query" [file]
    m = re.match(r'search_(?:dir|file)\s+"?([^"]+)"?(?:\s+(.+))?', cmd)
    if m: return m.group(2).strip() if m.group(2) else ""

    # cat <file>
    m = re.match(r"cat\s+(.+)", cmd)
    if m: return m.group(1).strip()

    # create <file>
    m = re.match(r"create\s+(.+)", cmd)
    if m: return m.group(1).strip()

    return ""


def extract_search_query(command: str) -> str:
    """Extract search query from search commands."""
    m = re.match(r'(?:find_file|search_dir|search_file|grep)\s+"?([^"]+)"?', command)
    if m: return m.group(1).strip()
    return ""


def extract_edit_size(command: str) -> int:
    """Extract number of lines being edited."""
    m = re.match(r"edit\s+(\d+):(\d+)", command)
    if m:
        return int(m.group(2)) - int(m.group(1)) + 1
    return 0


def file_hash(filename: str) -> int:
    """Hash a filename to an integer for feature encoding."""
    if not filename: return 0
    return int(hashlib.md5(filename.encode()).hexdigest()[:8], 16) % 10000


def build_content_features(trajs: list[dict]) -> pd.DataFrame:
    """Build content-aware features from trajectories."""
    rows = []

    for traj in trajs:
        transitions = traj["transitions"]
        success = traj["final_success"]
        instance_id = traj["instance_id"]
        traj_id = f"{instance_id}_{traj['model']}"

        # Per-trajectory tracking
        files_read = set()         # files agent has opened/read
        files_edited = set()       # files agent has edited
        files_with_errors = set()  # files where errors occurred
        current_file = ""          # currently open file
        search_queries = []        # all search queries
        search_hits = 0            # searches that found results
        search_misses = 0          # searches that found nothing
        obs_lengths = []           # observation lengths over time
        file_action_count = defaultdict(int)  # actions per file
        file_edit_lines = defaultdict(int)    # lines edited per file

        for t, tr in enumerate(transitions):
            action = tr["action"]
            obs = tr["observation"]
            atype = action.get("action_type", "run_command")
            command = action.get("command", "")
            reasoning = action.get("reasoning", "")
            obs_error = obs.get("has_error", False)
            obs_text = obs.get("summary", "")
            obs_len = obs.get("content_length", len(obs_text))
            matches = obs.get("matches_found", 0)

            target_file = extract_target_file(command, atype)
            if target_file == "__current_file__":
                target_file = current_file

            # Update tracking
            if atype == "read_file" and target_file:
                files_read.add(target_file)
                current_file = target_file
            elif atype == "edit_file":
                if target_file:
                    files_edited.add(target_file)
                edit_size = extract_edit_size(command)
                file_edit_lines[target_file or current_file] += edit_size
            elif atype == "search":
                query = extract_search_query(command)
                if query:
                    search_queries.append(query)
                if matches > 0:
                    search_hits += 1
                else:
                    search_misses += 1

            if obs_error and target_file:
                files_with_errors.add(target_file)

            if target_file:
                file_action_count[target_file] += 1

            obs_lengths.append(obs_len)

            # ═══ Build features for this step ═══

            feat = {}

            # ── Basic stats (same as before) ──
            feat["step"] = t
            feat["num_reads"] = len(files_read)
            feat["num_edits_total"] = sum(file_edit_lines.values())
            feat["num_files_edited"] = len(files_edited)
            feat["num_errors"] = len(files_with_errors)

            # ── Content-aware state features ──

            # Knowledge coverage: how many unique files has agent seen?
            feat["unique_files_read"] = len(files_read)
            feat["unique_files_edited"] = len(files_edited)
            feat["knowledge_breadth"] = len(files_read | files_edited)

            # Search effectiveness
            total_searches = search_hits + search_misses
            feat["search_hit_ratio"] = search_hits / total_searches if total_searches > 0 else 0
            feat["search_miss_streak"] = 0
            # Count consecutive search misses at end
            for i in range(len(search_queries) - 1, -1, -1):
                if search_misses > 0:  # simplified
                    feat["search_miss_streak"] += 1
                    break

            # ── Information flow features (THE KEY ONES) ──

            # Does current action use info from previous steps?
            feat["edit_after_read_same_file"] = int(
                atype == "edit_file" and (target_file in files_read or current_file in files_read)
            )
            feat["edit_without_read"] = int(
                atype == "edit_file" and target_file not in files_read and current_file not in files_read
            )
            feat["editing_error_file"] = int(
                atype == "edit_file" and (target_file in files_with_errors or current_file in files_with_errors)
            )
            feat["revisiting_file"] = int(
                target_file in files_read and atype == "read_file" and file_action_count.get(target_file, 0) > 1
            )

            # File focus: how deep is the agent on current file?
            feat["depth_on_current_file"] = file_action_count.get(target_file or current_file, 0)
            feat["lines_edited_current_file"] = file_edit_lines.get(target_file or current_file, 0)

            # Observation trend: are we getting useful info?
            if len(obs_lengths) >= 3:
                recent = obs_lengths[-3:]
                feat["obs_length_trend"] = (recent[-1] - recent[0]) / (recent[0] + 1)  # positive = growing
            else:
                feat["obs_length_trend"] = 0

            feat["obs_length"] = obs_len

            # ── Sequence features (from previous model) ──
            feat["consecutive_same_action"] = 0
            if t > 0:
                prev_atype = transitions[t-1]["action"].get("action_type", "")
                if atype == prev_atype:
                    # Count consecutive
                    c = 1
                    for j in range(t-1, -1, -1):
                        if transitions[j]["action"].get("action_type") == atype:
                            c += 1
                        else:
                            break
                    feat["consecutive_same_action"] = c

            # Read-then-edit count (proven useful from previous experiment)
            rte = 0
            for j in range(1, t + 1):
                if (transitions[j-1]["action"].get("action_type") == "read_file" and
                    transitions[j]["action"].get("action_type") == "edit_file"):
                    rte += 1
            feat["read_then_edit_count"] = rte

            # Error-retry count
            ert = 0
            for j in range(1, t + 1):
                if (transitions[j-1]["observation"].get("has_error") and
                    transitions[j]["action"].get("action_type") == transitions[j-1]["action"].get("action_type")):
                    ert += 1
            feat["error_retry_count"] = ert

            # ── Action features ──
            for at in ACTION_TYPES:
                feat[f"a_{at}"] = int(atype == at)
            feat["obs_has_error"] = int(obs_error)
            feat["has_reasoning"] = int(len(reasoning) > 20)
            feat["reasoning_length"] = min(len(reasoning), 500)
            feat["command_length"] = min(len(command), 300)
            feat["edit_size"] = extract_edit_size(command)

            # ── Target file features ──
            feat["target_file_hash"] = file_hash(target_file or current_file)
            feat["target_is_test"] = int("test" in (target_file or current_file).lower())
            feat["target_is_init"] = int("__init__" in (target_file or current_file))
            feat["target_is_config"] = int(any(x in (target_file or current_file).lower()
                                              for x in ["config", "setup", "settings"]))

            # ── Meta ──
            feat["final_success"] = int(success)
            feat["instance_id"] = instance_id
            feat["trajectory_id"] = traj_id

            rows.append(feat)

    return pd.DataFrame(rows).fillna(0)


def instance_split(ids, ratio=0.2, seed=42):
    rng = np.random.RandomState(seed)
    u = np.unique(ids)
    rng.shuffle(u)
    n = max(1, int(len(u) * ratio))
    test = set(u[:n])
    return np.array([i in test for i in ids])


def eval_model(y_true, y_prob, inst_ids, traj_ids, name):
    auc = roc_auc_score(y_true, y_prob)
    ic = it = 0
    for iid in np.unique(inst_ids):
        m = inst_ids == iid
        sp = y_prob[m & (y_true == 1)]
        fp = y_prob[m & (y_true == 0)]
        if len(sp) > 0 and len(fp) > 0:
            if sp.mean() > fp.mean(): ic += 1
            it += 1
    ir = ic / it if it > 0 else 0
    print(f"  {name:45s} AUC={auc:.4f}  InstRank={ir:.3f}({it})")
    return {"auc": auc, "instance_ranking": ir}


def main():
    print("Loading trajectories...")
    with open("data/swebench/transitions.jsonl", encoding="utf-8") as f:
        trajs = [json.loads(l) for l in f if l.strip()]
    print(f"  {len(trajs)} trajectories")

    print("Building content features...")
    df = build_content_features(trajs)
    print(f"  {len(df)} steps, {df.columns.size} features")

    y = df["final_success"].values.astype(np.float32)
    inst_ids = df["instance_id"].values
    traj_ids = df["trajectory_id"].values
    test_mask = instance_split(inst_ids, 0.2, seed=42)
    train_mask = ~test_mask

    meta_cols = ["final_success", "instance_id", "trajectory_id"]
    feature_cols = [c for c in df.columns if c not in meta_cols]

    params = {"objective": "binary", "metric": "auc", "learning_rate": 0.05,
              "num_leaves": 63, "max_depth": 8, "verbose": -1, "seed": 42,
              "is_unbalance": True, "min_child_samples": 50, "colsample_bytree": 0.7}

    # ── Full content model ──
    X_tr = df.loc[train_mask, feature_cols].values.astype(np.float32)
    X_te = df.loc[test_mask, feature_cols].values.astype(np.float32)

    dt = lgb.Dataset(X_tr, label=y[train_mask], feature_name=feature_cols)
    dv = lgb.Dataset(X_te, label=y[test_mask], reference=dt, feature_name=feature_cols)
    model = lgb.train(params, dt, 500, valid_sets=[dv], valid_names=["val"],
                     callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])
    p = model.predict(X_te)

    r = eval_model(y[test_mask], p, inst_ids[test_mask], traj_ids[test_mask],
                   "Content-aware model")

    # Feature importance
    fi = sorted(zip(feature_cols, model.feature_importance(importance_type="gain")),
               key=lambda x: -x[1])
    print(f"\n  Top 20 features:")
    for fn, fv in fi[:20]:
        if fv > 0:
            print(f"    {fn:40s} {fv:>10.0f}")

    # ── Ablation: remove content features, keep only basic ──
    basic_cols = ["step", "num_reads", "num_edits_total", "num_files_edited", "num_errors",
                  "consecutive_same_action", "obs_has_error", "obs_length",
                  "read_then_edit_count", "error_retry_count"] + [f"a_{at}" for at in ACTION_TYPES]
    basic_available = [c for c in basic_cols if c in feature_cols]

    X_tr_b = df.loc[train_mask, basic_available].values.astype(np.float32)
    X_te_b = df.loc[test_mask, basic_available].values.astype(np.float32)
    dt_b = lgb.Dataset(X_tr_b, label=y[train_mask])
    dv_b = lgb.Dataset(X_te_b, label=y[test_mask], reference=dt_b)
    model_b = lgb.train(params, dt_b, 500, valid_sets=[dv_b], valid_names=["val"],
                       callbacks=[lgb.early_stopping(30), lgb.log_evaluation(0)])
    p_b = model_b.predict(X_te_b)
    r_b = eval_model(y[test_mask], p_b, inst_ids[test_mask], traj_ids[test_mask],
                     "Basic model (no content features)")

    delta = r["auc"] - r_b["auc"]
    print(f"\n  Content feature uplift: Δ AUC = {delta:+.4f}")
    if delta > 0.02:
        print(f"  → SIGNIFICANT: content features (what was read/edited) help predict success")
    elif delta > 0.005:
        print(f"  → MODEST improvement from content features")
    else:
        print(f"  → MINIMAL: content features don't help much")

    Path("results").mkdir(exist_ok=True)
    with open("results/content_features.json", "w") as f_out:
        json.dump({"content_model": r, "basic_model": r_b, "delta_auc": delta,
                   "top_features": [(n, float(v)) for n, v in fi[:20] if v > 0]},
                  f_out, indent=2, default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else x)
    model.save_model("results/q_content_model.txt")
    print(f"\nSaved to results/")


if __name__ == "__main__":
    main()
