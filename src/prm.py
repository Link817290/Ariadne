"""Process Reward Model (PRM): step-level quality evaluation using LLM.

Asks an LLM to evaluate each step's quality, providing:
  - progress_score (0-10): does this action advance toward solving?
  - quality_score (0-10): is this the right action at this point?

Reference: OpenAI "Let's Verify Step by Step" (2023), AgentPRM (2025).

The LLM provides code-semantic understanding that tabular models cannot:
  - "Is this edit fixing the right bug?"
  - "Is this search targeting the relevant file?"
  - "Is the agent's reasoning correct?"
"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

# Default config — override via PRM(api_url=..., model=...)
DEFAULT_API_URL = "http://192.168.77.20:8999/v1/chat/completions"
DEFAULT_MODEL = "clawtics-standard"


class PRM:
    """Process Reward Model: LLM-based step-level scoring."""

    def __init__(self, api_url: str = DEFAULT_API_URL, model: str = DEFAULT_MODEL,
                 max_tokens: int = 2000, temperature: float = 0.1, workers: int = 4):
        self.api_url = api_url
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.workers = workers

    def _call_llm(self, prompt: str) -> str:
        try:
            resp = requests.post(self.api_url, json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
            }, timeout=120)
            msg = resp.json()["choices"][0]["message"]
            content = msg.get("content") or ""
            if not content.strip():
                content = msg.get("reasoning") or ""
            return content.strip()
        except Exception as e:
            return f"ERROR: {e}"

    def _build_prompt(self, problem: str, history: list[dict],
                      step: dict, step_idx: int, total_steps: int) -> str:
        # History summary: last 8 steps
        history_lines = []
        for i, h in enumerate(history[-8:]):
            status = "✓" if not h["observation"]["has_error"] else "✗"
            history_lines.append(f"Step {i+1}: [{status}] {h['action_type']} {h['command'][:80]}")
        history_text = "\n".join(history_lines) if history_lines else "Agent just started."

        obs = step["observation"]
        return f"""You are evaluating an AI coding agent's action during a bug-fixing task.

## Problem
{problem[:1500]}

## Agent's History
{history_text}

## Current Step ({step_idx + 1}/{total_steps})
Action: {step['action_type']}
Command: {step.get('command', '')[:300]}
Reasoning: {step.get('reasoning', '')[:300]}
Result: {"ERROR - " if obs['has_error'] else ""}{obs['summary'][:300]}

## Task
Rate this action on TWO dimensions. Reply ONLY in this exact format:
PROGRESS: [0-10] (does this action move toward solving the problem?)
QUALITY: [0-10] (is this the right action to take at this point?)
REASONING: [one sentence explaining your rating]"""

    def _parse_scores(self, response: str) -> dict:
        progress = 5
        quality = 5
        reasoning = ""
        m = re.search(r"PROGRESS:\s*(\d+)", response)
        if m: progress = min(10, int(m.group(1)))
        m = re.search(r"QUALITY:\s*(\d+)", response)
        if m: quality = min(10, int(m.group(1)))
        m = re.search(r"REASONING:\s*(.+)", response)
        if m: reasoning = m.group(1).strip()
        return {"progress": progress, "quality": quality, "reasoning": reasoning}

    def score_trajectory(self, traj: dict, max_steps: int = 15) -> dict:
        """Score all steps in a trajectory."""
        steps = traj["steps"][:max_steps]
        problem = traj.get("problem_text", f"Instance: {traj['instance_id']}")

        scored = []
        for i, step in enumerate(steps):
            prompt = self._build_prompt(problem, steps[:i], step, i, len(steps))
            response = self._call_llm(prompt)
            scores = self._parse_scores(response)
            scored.append({"step": i, "action_type": step["action_type"], **scores})
            time.sleep(0.05)

        avg_p = sum(s["progress"] for s in scored) / len(scored) if scored else 0
        avg_q = sum(s["quality"] for s in scored) / len(scored) if scored else 0

        return {
            "instance_id": traj["instance_id"],
            "model": traj.get("model", ""),
            "final_success": traj["final_success"],
            "num_steps": len(scored),
            "scored_steps": scored,
            "avg_progress": round(avg_p, 2),
            "avg_quality": round(avg_q, 2),
        }

    def score_batch(self, trajs: list[dict], max_steps: int = 15) -> list[dict]:
        """Score multiple trajectories in parallel."""
        results = [None] * len(trajs)

        def process(idx_traj):
            idx, traj = idx_traj
            return idx, self.score_trajectory(traj, max_steps)

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {pool.submit(process, (i, t)): i for i, t in enumerate(trajs)}
            done = 0
            for future in as_completed(futures):
                idx, result = future.result()
                results[idx] = result
                done += 1
                tag = "✓" if result["final_success"] else "✗"
                print(f"  [{done}/{len(trajs)}] {tag} {result['instance_id'][:35]:35s} "
                      f"P={result['avg_progress']:.1f} Q={result['avg_quality']:.1f}")

        return [r for r in results if r]

    def save_scores(self, scores: list[dict], path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for s in scores:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")

    def load_scores(self, path: str) -> list[dict]:
        with open(path, encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]
