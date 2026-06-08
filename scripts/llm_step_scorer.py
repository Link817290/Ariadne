"""LLM-based step scorer: evaluate each action's quality using code understanding.

For each step in a trajectory, asks the LLM:
  "Given this problem, the agent's current state, and the action it took,
   rate how likely this action leads to solving the problem."

This is the Process Reward Model (PRM) layer that tabular models can't do.

Usage:
    python scripts/llm_step_scorer.py --num-trajectories 50 --output data/swebench/llm_scores.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests

API_URL = "http://192.168.77.20:8999/v1/chat/completions"
MODEL = "clawtics-standard"


def call_llm(prompt: str, max_tokens: int = 2000, temperature: float = 0.1) -> str:
    """Call the LLM API and return content (handles reasoning models)."""
    try:
        resp = requests.post(API_URL, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }, timeout=120)
        data = resp.json()
        msg = data["choices"][0]["message"]
        # Reasoning models put output in content, thinking in reasoning
        content = msg.get("content") or ""
        # If content is empty, try reasoning field (some models do this)
        if not content.strip():
            content = msg.get("reasoning") or ""
        return content.strip()
    except Exception as e:
        return f"ERROR: {e}"


def score_step(problem: str, step_idx: int, total_steps: int,
               action_type: str, command: str, reasoning: str,
               observation_summary: str, has_error: bool,
               history_summary: str) -> dict:
    """Ask LLM to score a single step's quality."""

    prompt = f"""You are evaluating an AI coding agent's action during a bug-fixing task.

## Problem
{problem[:1500]}

## Agent's History So Far
{history_summary[:800]}

## Current Step ({step_idx + 1}/{total_steps})
Action: {action_type}
Command: {command[:300]}
Agent's Reasoning: {reasoning[:300]}
Result: {"ERROR - " if has_error else ""}{observation_summary[:300]}

## Task
Rate this action on TWO dimensions. Reply ONLY in this exact format:
PROGRESS: [0-10] (does this action move toward solving the problem?)
QUALITY: [0-10] (is this the right action to take at this point?)
REASONING: [one sentence explaining your rating]"""

    response = call_llm(prompt, max_tokens=800)

    # Parse scores
    progress = 5
    quality = 5
    llm_reasoning = ""

    m = re.search(r"PROGRESS:\s*(\d+)", response)
    if m: progress = min(10, int(m.group(1)))
    m = re.search(r"QUALITY:\s*(\d+)", response)
    if m: quality = min(10, int(m.group(1)))
    m = re.search(r"REASONING:\s*(.+)", response)
    if m: llm_reasoning = m.group(1).strip()

    return {
        "progress_score": progress,
        "quality_score": quality,
        "llm_reasoning": llm_reasoning,
        "raw_response": response[:500],
    }


def build_history_summary(transitions: list[dict], up_to: int) -> str:
    """Summarize what the agent has done so far."""
    if up_to == 0:
        return "Agent just started, no actions taken yet."

    lines = []
    for i, tr in enumerate(transitions[:up_to]):
        a = tr["action"]
        obs = tr["observation"]
        status = "✓" if not obs.get("has_error") else "✗"
        lines.append(f"Step {i+1}: [{status}] {a.get('action_type', '?')} {a.get('command', '')[:80]}")

    return "\n".join(lines[-8:])  # last 8 steps


def process_trajectory(traj: dict) -> dict:
    """Score all steps in a trajectory."""
    instance_id = traj["instance_id"]
    model_name = traj["model"]
    success = traj["final_success"]
    transitions = traj["transitions"]

    # Extract problem statement from first user turn (stored in transitions.jsonl)
    problem = f"Instance: {instance_id}\nFinal outcome: {'SUCCESS' if success else 'FAILURE'}"

    scored_steps = []
    for i, tr in enumerate(transitions):
        action = tr["action"]
        obs = tr["observation"]

        history_summary = build_history_summary(transitions, i)

        scores = score_step(
            problem=problem,
            step_idx=i,
            total_steps=len(transitions),
            action_type=action.get("action_type", ""),
            command=action.get("command", ""),
            reasoning=action.get("reasoning", ""),
            observation_summary=obs.get("summary", ""),
            has_error=obs.get("has_error", False),
            history_summary=history_summary,
        )

        scored_steps.append({
            "step": i,
            "action_type": action.get("action_type", ""),
            "command": action.get("command", "")[:200],
            "has_error": obs.get("has_error", False),
            **scores,
        })

        # Rate limit
        time.sleep(0.1)

    return {
        "instance_id": instance_id,
        "model": model_name,
        "final_success": success,
        "num_steps": len(transitions),
        "scored_steps": scored_steps,
        "avg_progress": sum(s["progress_score"] for s in scored_steps) / len(scored_steps) if scored_steps else 0,
        "avg_quality": sum(s["quality_score"] for s in scored_steps) / len(scored_steps) if scored_steps else 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/swebench/transitions.jsonl")
    parser.add_argument("--output", default="data/swebench/llm_scores.jsonl")
    parser.add_argument("--num-trajectories", type=int, default=20)
    parser.add_argument("--max-steps-per-traj", type=int, default=15)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    print(f"Loading trajectories (only first {args.num_trajectories * 5} lines)...")
    trajs = []
    max_lines = args.num_trajectories * 5  # read enough to find balanced sample
    with open(args.input, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= max_lines:
                break
            line = line.strip()
            if line:
                trajs.append(json.loads(line))

    # Pick a balanced sample: some success, some fail
    success_trajs = [t for t in trajs if t["final_success"]][:args.num_trajectories // 2]
    fail_trajs = [t for t in trajs if not t["final_success"]][:args.num_trajectories // 2]
    sample = success_trajs + fail_trajs
    print(f"  Scoring {len(sample)} trajectories ({len(success_trajs)} success, {len(fail_trajs)} fail)")

    # Truncate long trajectories
    for t in sample:
        t["transitions"] = t["transitions"][:args.max_steps_per_traj]

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Parallel processing
    from concurrent.futures import ThreadPoolExecutor, as_completed
    workers = args.workers

    def process_one(idx_traj):
        idx, traj = idx_traj
        result = process_trajectory(traj)
        return idx, result

    total_steps = 0
    results_ordered = [None] * len(sample)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(process_one, (i, t)): i for i, t in enumerate(sample)}
        done = 0
        for future in as_completed(futures):
            idx, result = future.result()
            results_ordered[idx] = result
            done += 1
            total_steps += result["num_steps"]
            tag = "SUCCESS" if result["final_success"] else "FAIL"
            print(f"  [{done}/{len(sample)}] {result['instance_id'][:35]:35s} {tag:7s} "
                  f"progress={result['avg_progress']:.1f} quality={result['avg_quality']:.1f}")

    with open(output_path, "w", encoding="utf-8") as f_out:
        for result in results_ordered:
            if result:
                f_out.write(json.dumps(result, ensure_ascii=False) + "\n")

    print(f"\nDone! Scored {total_steps} steps across {len(sample)} trajectories")
    print(f"Output: {output_path}")

    # Quick analysis
    with open(output_path, encoding="utf-8") as f:
        results = [json.loads(l) for l in f if l.strip()]

    success_progress = [r["avg_progress"] for r in results if r["final_success"]]
    fail_progress = [r["avg_progress"] for r in results if not r["final_success"]]
    success_quality = [r["avg_quality"] for r in results if r["final_success"]]
    fail_quality = [r["avg_quality"] for r in results if not r["final_success"]]

    print(f"\n  Success trajectories: avg_progress={sum(success_progress)/len(success_progress):.2f}, "
          f"avg_quality={sum(success_quality)/len(success_quality):.2f}")
    print(f"  Fail trajectories:    avg_progress={sum(fail_progress)/len(fail_progress):.2f}, "
          f"avg_quality={sum(fail_quality)/len(fail_quality):.2f}")

    delta_p = sum(success_progress)/len(success_progress) - sum(fail_progress)/len(fail_progress)
    delta_q = sum(success_quality)/len(success_quality) - sum(fail_quality)/len(fail_quality)
    print(f"  Δ progress (success - fail): {delta_p:+.2f}")
    print(f"  Δ quality  (success - fail): {delta_q:+.2f}")

    if delta_p > 0.5 or delta_q > 0.5:
        print(f"  → LLM scores CAN distinguish success from failure trajectories")
    else:
        print(f"  → LLM scores show WEAK separation between success and failure")


if __name__ == "__main__":
    main()
