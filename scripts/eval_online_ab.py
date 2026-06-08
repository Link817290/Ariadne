"""Online A/B test: baseline (random) vs Q-model guided agent.

Simulates NEW tasks (not in training set) and compares:
  A) Baseline: randomly pick from candidate actions
  B) Q-model: pick the action with highest Q(s,a)
  C) Q-model + cost/risk penalty
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models.lightgbm_model import QModel
from src.state_encoder import encode_state_action
from scripts.generate_trajectories import (
    ACTION_COSTS, ACTION_RISKS, DESTRUCTIVE_ACTIONS, TARGET_TYPES,
    TASK_TEMPLATES, pick_action_type, STRATEGIES,
)

# ── Environment: given a state + chosen action, simulate what happens ──

def simulate_step(state: dict, action: dict, will_succeed: bool, progress: float, rng: random.Random):
    """Execute one action, return updated state and observation."""
    atype = action["action_type"]

    # Step failure probability depends on action quality and trajectory fate
    # "Good" actions (info-gathering early, validate late) fail less
    base_fail = 0.1
    if not will_succeed and progress > 0.5:
        base_fail = 0.4
    # Destructive actions more likely to fail
    if atype in DESTRUCTIVE_ACTIONS:
        base_fail += 0.05
    # Info-gathering is safer
    if atype in ("read_file", "search", "think", "plan", "read_doc"):
        base_fail = max(0.02, base_fail - 0.05)

    step_ok = rng.random() > base_fail
    cost = ACTION_COSTS.get(atype, 0.05) * rng.uniform(0.8, 1.2)

    # Update state
    new_state = dict(state)
    new_state["num_tool_calls"] += 1
    if not step_ok:
        new_state["num_failed_tool_calls"] += 1
        new_state["has_error"] = True
        new_state["last_error_type"] = rng.choice(["schema_error", "file_not_found", "timeout", "parse_error"])
    if atype == "read_file": new_state["num_file_reads"] += 1
    elif atype in ("write_file", "edit_file"): new_state["num_file_writes"] += 1
    elif atype == "run_command": new_state["num_commands"] += 1
    elif atype == "browse_web": new_state["num_browser_actions"] += 1
    if atype in ("think", "plan", "search", "read_file", "read_doc"):
        new_state["num_llm_calls"] += 1
    if atype == "validate":
        new_state["num_validations"] += 1
        if step_ok: new_state["validation_passed_so_far"] = True
    if atype == "plan": new_state["has_plan"] = True
    if atype in ("write_file", "generate_artifact"): new_state["has_artifact"] = True
    if atype == state.get("last_action_type", ""):
        new_state["repeated_action_count"] = state.get("repeated_action_count", 0) + 1
    else:
        new_state["repeated_action_count"] = 0
    new_state["last_action_type"] = atype
    new_state["cost_so_far"] = state.get("cost_so_far", 0) + cost
    if step_ok:
        new_state["progress_score"] = min(1.0, state.get("progress_score", 0) + rng.uniform(0.05, 0.15))
    else:
        new_state["progress_score"] = min(1.0, state.get("progress_score", 0) + rng.uniform(0.0, 0.03))
    if atype in ("read_file", "search", "read_doc", "browse_web") and step_ok:
        new_state["uncertainty_score"] = max(0.0, state.get("uncertainty_score", 0.7) - rng.uniform(0.05, 0.15))
    if atype in DESTRUCTIVE_ACTIONS:
        new_state["risk_score"] = min(1.0, state.get("risk_score", 0) + rng.uniform(0.02, 0.08))

    return new_state, step_ok, cost


def generate_candidates(progress: float, domain: str, rng: random.Random, n: int = 5):
    """Generate n candidate actions for this step."""
    all_types = list(ACTION_COSTS.keys())
    used = set()
    candidates = []
    for i in range(n):
        atype = rng.choice([t for t in all_types if t not in used] or all_types)
        used.add(atype)
        candidates.append({
            "action_id": chr(ord("a") + i),
            "action_type": atype,
            "target_type": TARGET_TYPES.get(atype, ""),
            "estimated_cost": ACTION_COSTS.get(atype, 0.05) * rng.uniform(0.5, 1.5),
            "estimated_risk": ACTION_RISKS.get(atype, 0.05) * rng.uniform(0.5, 1.5),
            "expected_info_gain": rng.uniform(0.1, 0.9),
            "is_destructive": atype in DESTRUCTIVE_ACTIONS,
            "requires_external_call": atype in {"call_api", "browse_web"},
            "requires_user_input": atype == "ask_user",
        })
    return candidates


# ── Selection strategies ──

def select_random(state, candidates, step, rng):
    return rng.randint(0, len(candidates) - 1)


def select_q_model(q_model, state, candidates, step):
    features = np.array([encode_state_action(state, a, step) for a in candidates])
    scores = q_model.predict(features)
    return int(np.argmax(scores))


def select_q_model_penalized(q_model, state, candidates, step, lambda_cost=0.5, mu_risk=0.3):
    features = np.array([encode_state_action(state, a, step) for a in candidates])
    scores = q_model.predict(features)
    for i, a in enumerate(candidates):
        scores[i] -= lambda_cost * a.get("estimated_cost", 0)
        scores[i] -= mu_risk * a.get("estimated_risk", 0)
    return int(np.argmax(scores))


# ── Run one task ──

def run_task(domain: str, task_id: str, selector_fn, max_steps: int = 20, seed: int = 0):
    """Run a single task with a given action selector. Returns metrics dict."""
    rng = random.Random(seed)

    # Determine ground truth: task difficulty (some tasks are harder)
    base_success_prob = 0.55 + rng.uniform(-0.15, 0.15)

    state = {
        "num_tool_calls": 0, "num_failed_tool_calls": 0,
        "num_file_reads": 0, "num_file_writes": 0,
        "num_commands": 0, "num_browser_actions": 0,
        "num_llm_calls": 0, "num_validations": 0,
        "has_plan": False, "has_observation": True,
        "has_artifact": False, "has_error": False,
        "validation_passed_so_far": False, "repeated_action_count": 0,
        "last_action_type": "", "last_error_type": "",
        "progress_score": 0.0, "uncertainty_score": 0.7,
        "risk_score": 0.0, "cost_so_far": 0.0,
    }

    total_cost = 0.0
    total_failed = 0
    repeated_actions = 0

    # The trajectory outcome depends on actions chosen:
    # Good action sequences increase success probability
    success_modifier = 0.0

    for step in range(max_steps):
        progress = step / max_steps
        candidates = generate_candidates(progress, domain, rng)

        # Select action
        idx = selector_fn(state, candidates, step, rng) if selector_fn.__code__.co_varnames[:1] == ('state',) \
            else selector_fn(state, candidates, step)
        idx = max(0, min(idx, len(candidates) - 1))
        chosen = candidates[idx]
        atype = chosen["action_type"]

        # Reward good patterns, penalize bad ones
        # Early planning/reading → good
        if progress < 0.3 and atype in ("plan", "think", "read_file", "search", "read_doc"):
            success_modifier += 0.03
        # Validate before finish → good
        if progress > 0.6 and atype == "validate":
            success_modifier += 0.04
        # Repeated retries → bad
        if atype == "retry" and state.get("last_action_type") == "retry":
            success_modifier -= 0.05
        # Destructive without reading first → bad
        if atype in DESTRUCTIVE_ACTIONS and state["num_file_reads"] == 0:
            success_modifier -= 0.03
        # Has plan → slightly good
        if state["has_plan"] and atype in ("write_file", "edit_file", "run_command"):
            success_modifier += 0.01

        # Determine if this trajectory will ultimately succeed
        # (we check probabilistically to keep it realistic)
        will_succeed = (base_success_prob + success_modifier) > 0.5

        state, step_ok, cost = simulate_step(state, chosen, will_succeed, progress, rng)
        total_cost += cost
        if not step_ok:
            total_failed += 1
        if state["repeated_action_count"] > 0:
            repeated_actions += 1

        # Early finish
        if atype == "finish" and progress > 0.3:
            break

    # Final outcome
    final_prob = base_success_prob + success_modifier
    # Add some noise
    final_prob += rng.uniform(-0.1, 0.1)
    success = final_prob > 0.5

    quality = 0.0
    if success:
        quality = min(1.0, max(0.0, 0.5 + success_modifier + rng.uniform(0, 0.3)))

    return {
        "task_id": task_id,
        "domain": domain,
        "success": success,
        "quality_score": round(quality, 3),
        "total_steps": step + 1,
        "total_cost": round(total_cost, 4),
        "total_failed_tool_calls": total_failed,
        "repeated_actions": repeated_actions,
        "final_progress": round(state["progress_score"], 3),
    }


# ── A/B test ──

def main():
    # Load trained Q model
    model_path = Path("results/q_model.txt")
    if not model_path.exists():
        print("Error: results/q_model.txt not found. Run train_q_model.py first.")
        sys.exit(1)

    q_model = QModel()
    q_model.load(model_path)
    print("Loaded Q model from", model_path)

    # Test on NEW tasks (index 100-149, training used 0-19)
    domains = ["code", "data", "docs", "research", "file_ops", "writing"]
    tasks_per_domain = 30
    seeds_per_task = 3  # Run each task 3 times for stability

    strategies = {
        "A_random": lambda s, c, step, rng: select_random(s, c, step, rng),
        "B_q_model": lambda s, c, step, rng: select_q_model(q_model, s, c, step),
        "C_q_model_penalized": lambda s, c, step, rng: select_q_model_penalized(q_model, s, c, step),
    }

    all_results: dict[str, list[dict]] = defaultdict(list)

    total_tasks = len(domains) * tasks_per_domain * seeds_per_task
    done = 0

    for domain in domains:
        for task_idx in range(100, 100 + tasks_per_domain):
            task_id = f"{domain}_{task_idx:03d}"
            for run_seed in range(seeds_per_task):
                seed = task_idx * 1000 + run_seed
                for strat_name, selector in strategies.items():
                    result = run_task(domain, task_id, selector, max_steps=20, seed=seed)
                    result["strategy"] = strat_name
                    result["run_seed"] = run_seed
                    all_results[strat_name].append(result)
                done += 1

    # ── Aggregate results ──
    print(f"\n{'='*70}")
    print(f"ONLINE A/B TEST RESULTS  ({tasks_per_domain} tasks/domain × {len(domains)} domains × {seeds_per_task} runs)")
    print(f"{'='*70}\n")

    header = f"{'Strategy':<25} {'Success%':>9} {'AvgCost':>9} {'AvgSteps':>9} {'FailCalls':>10} {'Quality':>9}"
    print(header)
    print("-" * len(header))

    summary = {}
    for strat_name in ["A_random", "B_q_model", "C_q_model_penalized"]:
        results = all_results[strat_name]
        n = len(results)
        success_rate = sum(r["success"] for r in results) / n
        avg_cost = sum(r["total_cost"] for r in results) / n
        avg_steps = sum(r["total_steps"] for r in results) / n
        avg_failed = sum(r["total_failed_tool_calls"] for r in results) / n
        avg_quality = sum(r["quality_score"] for r in results if r["success"]) / max(1, sum(r["success"] for r in results))

        print(f"{strat_name:<25} {success_rate:>8.1%} {avg_cost:>9.4f} {avg_steps:>9.1f} {avg_failed:>10.1f} {avg_quality:>9.3f}")
        summary[strat_name] = {
            "success_rate": round(success_rate, 4),
            "avg_cost": round(avg_cost, 4),
            "avg_steps": round(avg_steps, 2),
            "avg_failed_tool_calls": round(avg_failed, 2),
            "avg_quality": round(avg_quality, 4),
            "n": n,
        }

    # ── Per-domain breakdown ──
    print(f"\n{'='*70}")
    print("PER-DOMAIN BREAKDOWN")
    print(f"{'='*70}\n")

    for domain in domains:
        print(f"\n  [{domain}]")
        dheader = f"    {'Strategy':<25} {'Success%':>9} {'AvgCost':>9} {'AvgSteps':>9}"
        print(dheader)
        print("    " + "-" * (len(dheader) - 4))
        for strat_name in ["A_random", "B_q_model", "C_q_model_penalized"]:
            results = [r for r in all_results[strat_name] if r["domain"] == domain]
            n = len(results)
            if n == 0: continue
            sr = sum(r["success"] for r in results) / n
            ac = sum(r["total_cost"] for r in results) / n
            ast = sum(r["total_steps"] for r in results) / n
            print(f"    {strat_name:<25} {sr:>8.1%} {ac:>9.4f} {ast:>9.1f}")

    # ── Improvement summary ──
    print(f"\n{'='*70}")
    print("IMPROVEMENT vs BASELINE")
    print(f"{'='*70}\n")

    base = summary["A_random"]
    for strat in ["B_q_model", "C_q_model_penalized"]:
        s = summary[strat]
        sr_delta = s["success_rate"] - base["success_rate"]
        cost_delta = s["avg_cost"] - base["avg_cost"]
        step_delta = s["avg_steps"] - base["avg_steps"]
        fail_delta = s["avg_failed_tool_calls"] - base["avg_failed_tool_calls"]
        print(f"  {strat} vs A_random:")
        print(f"    Success rate:  {sr_delta:+.1%}")
        print(f"    Avg cost:      {cost_delta:+.4f} ({'saved' if cost_delta < 0 else 'more'})")
        print(f"    Avg steps:     {step_delta:+.1f}")
        print(f"    Failed calls:  {fail_delta:+.1f}")
        print()

    # Save
    results_path = Path("results/ab_test_results.json")
    with open(results_path, "w") as f:
        json.dump({
            "summary": summary,
            "config": {
                "tasks_per_domain": tasks_per_domain,
                "domains": domains,
                "seeds_per_task": seeds_per_task,
            },
        }, f, indent=2)
    print(f"Results saved to {results_path}")


if __name__ == "__main__":
    main()
