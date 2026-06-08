"""Step-by-step agent runner with full state capture at every step.

Instead of letting the agent run freely, we:
1. Present current state to agent, ask for ONE action
2. Execute that action
3. Snapshot full state (git diff, validator score, code health)
4. Record (s_t, a_t, o_t, s_{t+1}, reward)
5. Repeat until done

This gives us per-step state transition data:
  s_{t+1} = T(s_t, a_t, o_t)
  r_t = R(s_t, a_t, s_{t+1})

For training:
  V(s_t) = P(Y=1 | s_t)           — state value
  Q(s_t, a_t) = P(Y=1 | s_t, a_t)  — action value

Usage:
    python scripts/step_by_step_runner.py --task code_001 --strategy methodical
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PYTHON = r"C:\Users\Link\AppData\Local\Programs\Python\Python313\python.exe"
PROJECT_ROOT = Path(__file__).parent.parent


# ═══════════════════════════════════════════════════════════════════════
# State Extraction: everything we can objectively measure
# ═══════════════════════════════════════════════════════════════════════

def extract_state(worktree_path: str, task_id: str, step_history: list[dict]) -> dict:
    """Extract a comprehensive state snapshot from the worktree.

    This is the s_t in our MDP formulation.
    """
    task_dir = os.path.join(worktree_path, "tasks", "real", task_id)

    state = {}

    # ── 1. Git-level state (what has changed so far) ──
    state["git"] = extract_git_state(worktree_path)

    # ── 2. Code health (syntax errors, complexity) ──
    state["code_health"] = extract_code_health(task_dir)

    # ── 3. Validator state (how many tests pass RIGHT NOW) ──
    state["validator"] = extract_validator_state(task_dir)

    # ── 4. File inventory (what files exist, sizes, hashes) ──
    state["files"] = extract_file_inventory(task_dir)

    # ── 5. Execution history features (derived from step_history) ──
    state["history"] = extract_history_features(step_history)

    # ── 6. Distance-to-solution estimate ──
    state["progress"] = estimate_progress(state)

    return state


def extract_git_state(worktree_path: str) -> dict:
    """Git-level metrics: what has been modified."""
    # Diff stat
    result = subprocess.run(
        ["git", "diff", "--numstat"],
        capture_output=True, text=True, cwd=worktree_path,
    )
    total_added = 0
    total_removed = 0
    files_modified = []
    for line in result.stdout.strip().split("\n"):
        parts = line.split("\t")
        if len(parts) == 3:
            added = int(parts[0]) if parts[0] != "-" else 0
            removed = int(parts[1]) if parts[1] != "-" else 0
            total_added += added
            total_removed += removed
            files_modified.append(parts[2])

    # Untracked files
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        capture_output=True, text=True, cwd=worktree_path,
    )
    untracked = [l[3:].strip() for l in result.stdout.split("\n") if l.startswith("??")]
    modified_not_staged = [l[3:].strip() for l in result.stdout.split("\n") if l.startswith(" M")]

    return {
        "lines_added": total_added,
        "lines_removed": total_removed,
        "files_modified": files_modified,
        "num_files_modified": len(files_modified),
        "num_new_files": len(untracked),
        "new_files": untracked,
        "total_changes": total_added + total_removed,
    }


def extract_code_health(task_dir: str) -> dict:
    """Check code health: syntax errors, AST parseable, etc."""
    health = {
        "syntax_errors": [],
        "num_syntax_errors": 0,
        "all_parseable": True,
        "total_functions": 0,
        "total_classes": 0,
        "total_lines": 0,
    }

    py_files = list(Path(task_dir).glob("*.py"))
    for py_file in py_files:
        if py_file.name == "validate.py":
            continue
        try:
            source = py_file.read_text(encoding="utf-8")
            health["total_lines"] += len(source.split("\n"))
            tree = ast.parse(source)
            # Count functions and classes
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    health["total_functions"] += 1
                elif isinstance(node, ast.ClassDef):
                    health["total_classes"] += 1
        except SyntaxError as e:
            health["syntax_errors"].append({
                "file": py_file.name,
                "line": e.lineno,
                "message": str(e.msg),
            })
            health["all_parseable"] = False

    health["num_syntax_errors"] = len(health["syntax_errors"])
    return health


def extract_validator_state(task_dir: str) -> dict:
    """Run validator and capture detailed results."""
    val_path = os.path.join(task_dir, "validate.py")
    if not os.path.exists(val_path):
        return {"available": False, "passed": False, "score": 0.0, "output": "", "num_checks_passed": 0, "num_checks_total": 0}

    try:
        result = subprocess.run(
            [PYTHON, "validate.py"],
            capture_output=True, text=True, timeout=15,
            cwd=task_dir,
        )
        output = result.stdout.strip()
        passed = result.returncode == 0 and "PASS" in output

        # Try to extract pass/fail counts from output
        # Common patterns: "Results: 5/10 passed" or multiple "PASS:"/"FAIL:" lines
        pass_count = output.count("PASS")
        fail_count = output.count("FAIL")
        total = pass_count + fail_count if (pass_count + fail_count) > 0 else 1

        # Also look for "X/Y passed" pattern
        m = re.search(r"(\d+)/(\d+)\s*passed", output)
        if m:
            pass_count = int(m.group(1))
            total = int(m.group(2))

        score = pass_count / total if total > 0 else 0.0

        return {
            "available": True,
            "passed": passed,
            "score": round(score, 4),
            "output": output[:1000],
            "num_checks_passed": pass_count,
            "num_checks_total": total,
            "exit_code": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"available": True, "passed": False, "score": 0.0, "output": "timeout", "num_checks_passed": 0, "num_checks_total": 0}
    except Exception as e:
        return {"available": True, "passed": False, "score": 0.0, "output": str(e), "num_checks_passed": 0, "num_checks_total": 0}


def extract_file_inventory(task_dir: str) -> dict:
    """Inventory of task files: names, sizes, content hashes."""
    inventory = []
    for f in sorted(Path(task_dir).rglob("*")):
        if f.is_file() and "__pycache__" not in str(f):
            try:
                content = f.read_bytes()
                inventory.append({
                    "path": str(f.relative_to(task_dir)),
                    "size": len(content),
                    "hash": hashlib.md5(content).hexdigest()[:12],
                    "is_python": f.suffix == ".py",
                })
            except Exception:
                pass

    return {
        "files": inventory,
        "num_files": len(inventory),
        "total_size": sum(f["size"] for f in inventory),
    }


def extract_history_features(step_history: list[dict]) -> dict:
    """Derive features from the execution history so far."""
    if not step_history:
        return {
            "num_steps": 0,
            "num_reads": 0,
            "num_edits": 0,
            "num_writes": 0,
            "num_validates": 0,
            "num_failed_steps": 0,
            "num_unique_files_touched": 0,
            "last_action_type": "",
            "repeated_action_count": 0,
            "validator_score_history": [],
        }

    action_counts = {}
    files_touched = set()
    failed = 0
    repeated = 0
    validator_scores = []

    for i, step in enumerate(step_history):
        at = step.get("action_type", "")
        action_counts[at] = action_counts.get(at, 0) + 1
        if step.get("target"):
            files_touched.add(step["target"])
        if step.get("status") == "failure":
            failed += 1
        if i > 0 and step.get("action_type") == step_history[i-1].get("action_type"):
            repeated += 1
        if "validator_score" in step:
            validator_scores.append(step["validator_score"])

    last_action = step_history[-1].get("action_type", "") if step_history else ""

    return {
        "num_steps": len(step_history),
        "num_reads": action_counts.get("read_file", 0),
        "num_edits": action_counts.get("edit_file", 0),
        "num_writes": action_counts.get("write_file", 0),
        "num_validates": action_counts.get("validate", 0),
        "num_failed_steps": failed,
        "num_unique_files_touched": len(files_touched),
        "last_action_type": last_action,
        "repeated_action_count": repeated,
        "validator_score_history": validator_scores,
    }


def estimate_progress(state: dict) -> dict:
    """Estimate progress toward solution."""
    validator = state.get("validator", {})
    git = state.get("git", {})
    code = state.get("code_health", {})

    # Progress signals
    validator_score = validator.get("score", 0.0)
    has_changes = git.get("total_changes", 0) > 0
    no_syntax_errors = code.get("num_syntax_errors", 0) == 0
    validator_passed = validator.get("passed", False)

    # Composite progress score
    progress = 0.0
    if has_changes:
        progress += 0.2  # At least something was changed
    if no_syntax_errors:
        progress += 0.2  # Code still compiles
    progress += validator_score * 0.6  # Weighted validator score

    return {
        "validator_score": validator_score,
        "has_changes": has_changes,
        "no_syntax_errors": no_syntax_errors,
        "validator_passed": validator_passed,
        "composite_progress": round(progress, 4),
    }


# ═══════════════════════════════════════════════════════════════════════
# Reward Function: R(s_t, a_t, s_{t+1})
# ═══════════════════════════════════════════════════════════════════════

def compute_step_reward(s_before: dict, action: dict, s_after: dict) -> dict:
    """Compute multi-dimensional reward for a state transition.

    Returns reward components that can be combined:
      r_t = α·Δvalidator + β·Δprogress - λ·cost - μ·risk
    """
    v_before = s_before.get("progress", {}).get("validator_score", 0.0)
    v_after = s_after.get("progress", {}).get("validator_score", 0.0)
    p_before = s_before.get("progress", {}).get("composite_progress", 0.0)
    p_after = s_after.get("progress", {}).get("composite_progress", 0.0)

    # Syntax regression: did we break the code?
    syntax_before = s_before.get("code_health", {}).get("num_syntax_errors", 0)
    syntax_after = s_after.get("code_health", {}).get("num_syntax_errors", 0)
    syntax_delta = syntax_after - syntax_before

    # Validator improvement
    validator_delta = v_after - v_before

    # Did we pass where we didn't before?
    became_pass = (not s_before.get("progress", {}).get("validator_passed", False) and
                   s_after.get("progress", {}).get("validator_passed", False))

    # Cost (each action has a cost)
    action_type = action.get("action_type", "")
    cost_map = {
        "read_file": 0.01, "think": 0.01, "search": 0.02,
        "edit_file": 0.03, "write_file": 0.04, "run_command": 0.05,
        "validate": 0.02, "grep": 0.02, "glob": 0.01,
    }
    step_cost = cost_map.get(action_type, 0.02)

    # Composite reward
    reward = (
        2.0 * validator_delta        # Validator improvement is king
        + 0.5 * (p_after - p_before) # General progress
        - 0.3 * max(0, syntax_delta) # Penalty for breaking syntax
        - 0.1 * step_cost            # Small cost per action
        + 5.0 * float(became_pass)   # Big bonus for passing
    )

    return {
        "reward": round(reward, 4),
        "validator_delta": round(validator_delta, 4),
        "progress_delta": round(p_after - p_before, 4),
        "syntax_delta": syntax_delta,
        "step_cost": step_cost,
        "became_pass": became_pass,
        # Individual components for analysis
        "validator_score_before": v_before,
        "validator_score_after": v_after,
    }


# ═══════════════════════════════════════════════════════════════════════
# State Transition Recording
# ═══════════════════════════════════════════════════════════════════════

def record_transition(
    step_idx: int,
    s_before: dict,
    action: dict,
    observation: dict,
    s_after: dict,
    reward: dict,
) -> dict:
    """Record a single state transition: (s_t, a_t, o_t, s_{t+1}, r_t)."""
    return {
        "step": step_idx,
        "timestamp": time.time(),

        # s_t: state before action
        "state_before": {
            "git": s_before["git"],
            "code_health": {
                "num_syntax_errors": s_before["code_health"]["num_syntax_errors"],
                "all_parseable": s_before["code_health"]["all_parseable"],
                "total_functions": s_before["code_health"]["total_functions"],
                "total_lines": s_before["code_health"]["total_lines"],
            },
            "validator": {
                "score": s_before["validator"].get("score", 0),
                "passed": s_before["validator"].get("passed", False),
                "num_checks_passed": s_before["validator"].get("num_checks_passed", 0),
                "num_checks_total": s_before["validator"].get("num_checks_total", 0),
            },
            "history": s_before["history"],
            "progress": s_before["progress"],
        },

        # a_t: action taken
        "action": action,

        # o_t: observation (what happened)
        "observation": observation,

        # s_{t+1}: state after action
        "state_after": {
            "git": s_after["git"],
            "code_health": {
                "num_syntax_errors": s_after["code_health"]["num_syntax_errors"],
                "all_parseable": s_after["code_health"]["all_parseable"],
                "total_functions": s_after["code_health"]["total_functions"],
                "total_lines": s_after["code_health"]["total_lines"],
            },
            "validator": {
                "score": s_after["validator"].get("score", 0),
                "passed": s_after["validator"].get("passed", False),
                "num_checks_passed": s_after["validator"].get("num_checks_passed", 0),
                "num_checks_total": s_after["validator"].get("num_checks_total", 0),
            },
            "history": s_after["history"],
            "progress": s_after["progress"],
        },

        # r_t: reward
        "reward": reward,
    }


def save_trajectory(
    task_id: str,
    trajectory_id: str,
    domain: str,
    strategy: str,
    constraint: str,
    transitions: list[dict],
    final_success: bool,
    output_path: str,
):
    """Save complete trajectory with all transitions."""
    trajectory = {
        "task_id": task_id,
        "trajectory_id": trajectory_id,
        "domain": domain,
        "strategy": strategy,
        "constraint_profile": constraint,
        "final_success": final_success,
        "num_steps": len(transitions),
        "total_reward": sum(t["reward"]["reward"] for t in transitions),
        "final_validator_score": transitions[-1]["state_after"]["validator"]["score"] if transitions else 0,
        "transitions": transitions,
        "timestamp": time.time(),
    }

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(trajectory, f, indent=2, ensure_ascii=False)

    print(f"Saved trajectory: {len(transitions)} transitions, "
          f"success={final_success}, total_reward={trajectory['total_reward']:.3f}")
    return trajectory


# ═══════════════════════════════════════════════════════════════════════
# Demo: capture from an already-completed worktree
# ═══════════════════════════════════════════════════════════════════════

def capture_from_worktree(worktree_path: str, task_id: str, strategy: str) -> dict:
    """Capture state snapshots from a worktree where agent already ran.

    Since we can't replay step-by-step, we capture:
    - Initial state (from git baseline)
    - Final state (current worktree state)
    - A single transition: initial → final
    """
    print(f"Capturing states for {task_id}/{strategy}...")

    # Initial state (before agent acted)
    # We can approximate by looking at what files exist in task dir
    task_dir = os.path.join(worktree_path, "tasks", "real", task_id)

    # Final state (after agent acted)
    s_final = extract_state(worktree_path, task_id, [])

    print(f"  Git: {s_final['git']['num_files_modified']} files modified, "
          f"+{s_final['git']['lines_added']}/-{s_final['git']['lines_removed']}")
    print(f"  Code health: {s_final['code_health']['num_syntax_errors']} syntax errors")
    print(f"  Validator: score={s_final['validator'].get('score', 0):.2f}, "
          f"passed={s_final['validator'].get('passed', False)}")
    print(f"  Progress: {s_final['progress']['composite_progress']:.3f}")

    return s_final


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--strategy", default="methodical")
    args = parser.parse_args()

    state = capture_from_worktree(args.worktree, args.task, args.strategy)
    print(json.dumps(state["progress"], indent=2))
