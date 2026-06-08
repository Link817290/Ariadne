"""Generate simulated trajectory data for training Path Value Model.

This script generates realistic trajectory data by simulating agent execution
across multiple domains. Each task gets multiple trajectories with varying
strategies, some succeeding and some failing.

Usage:
    python scripts/generate_trajectories.py --domain code --num-tasks 20 --seed 42
    python scripts/generate_trajectories.py --all --num-tasks-per-domain 20
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.schema import (
    ActionType, Domain, CandidateAction, Observation, State,
    StepRecord, FinalResult,
)
from src.recorder import write_trajectory

# ── Task templates per domain ─────────────────────────────────────────

TASK_TEMPLATES = {
    "code": [
        "Fix CLI argument parsing bug in {tool}",
        "Add unit tests for {module} module",
        "Fix JSON merge bug when handling {edge_case}",
        "Refactor {function} to reduce complexity",
        "Fix boundary condition in {algorithm}",
        "Fix config parsing error for {format} files",
        "Add error handling to {endpoint} endpoint",
        "Fix race condition in {component}",
        "Implement {feature} feature",
        "Fix memory leak in {service}",
        "Add input validation for {field}",
        "Fix regex pattern for {pattern_type}",
        "Migrate {old_api} to {new_api}",
        "Fix encoding issue in {file_handler}",
        "Add retry logic to {operation}",
        "Fix off-by-one error in {loop}",
        "Add logging to {module}",
        "Fix null pointer in {method}",
        "Optimize {query} database query",
        "Fix CORS issue in {endpoint}",
    ],
    "data": [
        "Clean CSV file with {issue} issues",
        "Merge {n} JSON files into unified schema",
        "Extract {field_type} fields from raw data",
        "Generate statistical report from {dataset}",
        "Detect anomalies in {metric} column",
        "Convert Excel to JSON with {constraint}",
        "Deduplicate records in {table}",
        "Pivot {dataset} by {dimension}",
        "Fill missing values in {column}",
        "Validate data against {schema} schema",
        "Normalize {column} values",
        "Aggregate {metric} by {group}",
        "Parse nested {format} into flat table",
        "Filter {dataset} by {condition}",
        "Calculate running {statistic} over {window}",
        "Join {table_a} and {table_b} on {key}",
        "Generate histogram for {distribution}",
        "Encode categorical {column}",
        "Sample {n} records stratified by {column}",
        "Export {dataset} to {format}",
    ],
    "docs": [
        "Summarize {doc_type} document",
        "Extract citations from {paper}",
        "Generate Markdown report from {source}",
        "Compare two versions of {document}",
        "Extract TODO items from meeting notes",
        "Extract key fields from {contract_type} contract",
        "Generate changelog from {commits}",
        "Create API documentation for {module}",
        "Proofread and fix {document}",
        "Convert {format_a} to {format_b}",
        "Extract tables from {pdf}",
        "Summarize {n} pages of {doc_type}",
        "Generate executive summary of {report}",
        "Index {doc_type} by {criteria}",
        "Extract action items from {meeting}",
        "Merge {n} documents into one",
        "Translate {document} key sections",
        "Create FAQ from {source}",
        "Generate outline for {topic}",
        "Annotate {document} with comments",
    ],
    "research": [
        "Search recent papers on {topic}",
        "Compare {n} open-source {tool_type} projects",
        "Generate sourced report on {topic}",
        "Analyze pros/cons of {technology}",
        "Create competitive analysis for {product}",
        "Find best practices for {practice}",
        "Survey {field} landscape",
        "Compile resource list for {topic}",
        "Evaluate {framework} for {use_case}",
        "Summarize {conference} key findings",
        "Track {metric} trends in {industry}",
        "Review {n} implementations of {algorithm}",
        "Find alternatives to {tool}",
        "Research {regulation} compliance requirements",
        "Map {ecosystem} ecosystem",
        "Benchmark {tool_a} vs {tool_b}",
        "Identify gaps in {field}",
        "Create reading list for {topic}",
        "Analyze {dataset} trends",
        "Review security of {library}",
    ],
    "file_ops": [
        "Batch rename files matching {pattern}",
        "Classify files by {criteria} into folders",
        "Detect duplicate files in {directory}",
        "Convert {format_a} images to {format_b}",
        "Organize directory structure by {rule}",
        "Compress and verify {archive_type} archive",
        "Find files larger than {size}",
        "Sync {dir_a} with {dir_b}",
        "Clean up {file_type} temp files",
        "Generate file manifest for {directory}",
        "Split large {file_type} into chunks",
        "Merge {n} small files into one",
        "Validate {file_type} file integrity",
        "Flatten nested directory structure",
        "Create backup of {directory}",
        "Sort files by {attribute}",
        "Remove empty directories",
        "Convert line endings in {directory}",
        "Extract {file_type} from archive",
        "Calculate directory size summary",
    ],
    "writing": [
        "Write blog post about {topic}",
        "Rewrite marketing copy for {product}",
        "Polish report on {subject}",
        "Generate {n} title variations for {article}",
        "Iterate on copy based on {feedback}",
        "Write technical tutorial for {tool}",
        "Create email newsletter about {topic}",
        "Draft press release for {event}",
        "Write product description for {product}",
        "Create social media posts for {campaign}",
        "Write documentation for {feature}",
        "Rewrite {content} for {audience}",
        "Generate FAQ for {product}",
        "Write case study about {project}",
        "Create onboarding guide for {tool}",
        "Adapt {content} for {platform}",
        "Write comparison article: {a} vs {b}",
        "Create landing page copy for {product}",
        "Write error messages for {feature}",
        "Draft proposal for {project}",
    ],
}

# ── Action generation strategies ──────────────────────────────────────

# Strategies define how an agent might approach a task
# Each strategy is a sequence of action type probabilities per phase

STRATEGIES = {
    "methodical": {
        # Plan first, gather info, then execute
        "phases": [
            {"actions": ["plan", "think"], "weight": 0.3},
            {"actions": ["read_file", "search", "read_doc"], "weight": 0.3},
            {"actions": ["write_file", "edit_file", "run_command", "generate_artifact"], "weight": 0.25},
            {"actions": ["validate", "debug"], "weight": 0.1},
            {"actions": ["finish"], "weight": 0.05},
        ],
        "success_bias": 0.75,
        "avg_steps": 10,
    },
    "aggressive": {
        # Jump straight to execution with minimal planning
        "phases": [
            {"actions": ["think"], "weight": 0.1},
            {"actions": ["run_command", "write_file", "call_api"], "weight": 0.5},
            {"actions": ["debug", "retry"], "weight": 0.25},
            {"actions": ["validate"], "weight": 0.1},
            {"actions": ["finish"], "weight": 0.05},
        ],
        "success_bias": 0.45,
        "avg_steps": 8,
    },
    "exploratory": {
        # Read everything first, then act
        "phases": [
            {"actions": ["search", "read_file", "browse_web", "read_doc"], "weight": 0.45},
            {"actions": ["think", "plan"], "weight": 0.15},
            {"actions": ["write_file", "edit_file", "transform_data", "generate_artifact"], "weight": 0.2},
            {"actions": ["validate"], "weight": 0.15},
            {"actions": ["finish"], "weight": 0.05},
        ],
        "success_bias": 0.65,
        "avg_steps": 14,
    },
    "iterative": {
        # Try, fail, retry cycle
        "phases": [
            {"actions": ["think"], "weight": 0.05},
            {"actions": ["run_command", "write_file", "edit_file"], "weight": 0.25},
            {"actions": ["validate", "debug"], "weight": 0.2},
            {"actions": ["retry", "edit_file", "run_command"], "weight": 0.35},
            {"actions": ["validate", "finish"], "weight": 0.15},
        ],
        "success_bias": 0.55,
        "avg_steps": 12,
    },
    "minimal": {
        # Do the absolute minimum
        "phases": [
            {"actions": ["read_file"], "weight": 0.2},
            {"actions": ["edit_file", "write_file"], "weight": 0.4},
            {"actions": ["finish"], "weight": 0.4},
        ],
        "success_bias": 0.35,
        "avg_steps": 5,
    },
}

# ── Simulation helpers ────────────────────────────────────────────────

ACTION_COSTS = {
    "think": 0.01, "plan": 0.02, "ask_user": 0.0, "search": 0.05,
    "read_file": 0.02, "write_file": 0.04, "edit_file": 0.03,
    "run_command": 0.06, "call_api": 0.08, "browse_web": 0.10,
    "read_doc": 0.03, "extract_data": 0.04, "transform_data": 0.05,
    "generate_artifact": 0.07, "validate": 0.03, "debug": 0.05,
    "retry": 0.06, "summarize": 0.03, "finish": 0.01,
}

ACTION_RISKS = {
    "think": 0.0, "plan": 0.0, "ask_user": 0.0, "search": 0.02,
    "read_file": 0.01, "write_file": 0.15, "edit_file": 0.10,
    "run_command": 0.20, "call_api": 0.12, "browse_web": 0.05,
    "read_doc": 0.01, "extract_data": 0.03, "transform_data": 0.08,
    "generate_artifact": 0.10, "validate": 0.02, "debug": 0.05,
    "retry": 0.15, "summarize": 0.01, "finish": 0.0,
}

DESTRUCTIVE_ACTIONS = {"write_file", "run_command", "edit_file"}

TARGET_TYPES = {
    "think": "thought", "plan": "plan", "ask_user": "user",
    "search": "codebase", "read_file": "file", "write_file": "file",
    "edit_file": "file", "run_command": "shell", "call_api": "api",
    "browse_web": "url", "read_doc": "document", "extract_data": "data",
    "transform_data": "data", "generate_artifact": "artifact",
    "validate": "output", "debug": "error", "retry": "previous",
    "summarize": "content", "finish": "task",
}


def generate_task_id(domain: str, index: int) -> str:
    return f"{domain}_{index:03d}"


def generate_task_description(domain: str, rng: random.Random) -> str:
    template = rng.choice(TASK_TEMPLATES[domain])
    # Fill placeholders with dummy values
    placeholders = {
        "tool": rng.choice(["argparse", "click", "typer", "fire"]),
        "module": rng.choice(["auth", "parser", "cache", "config", "utils"]),
        "edge_case": rng.choice(["null values", "nested arrays", "empty objects", "unicode"]),
        "function": rng.choice(["processData", "handleRequest", "parseConfig", "validateInput"]),
        "algorithm": rng.choice(["binary search", "sorting", "pagination", "hashing"]),
        "format": rng.choice(["YAML", "TOML", "INI", "JSON"]),
        "endpoint": rng.choice(["/api/users", "/api/auth", "/api/data", "/api/upload"]),
        "component": rng.choice(["queue", "cache", "worker", "scheduler"]),
        "feature": rng.choice(["search", "export", "notification", "batch"]),
        "service": rng.choice(["worker", "api", "scheduler", "monitor"]),
        "field": rng.choice(["email", "phone", "date", "amount"]),
        "pattern_type": rng.choice(["email", "URL", "IP", "date"]),
        "old_api": "v1", "new_api": "v2",
        "file_handler": rng.choice(["csv_reader", "json_parser", "xml_loader"]),
        "operation": rng.choice(["upload", "download", "sync", "backup"]),
        "loop": rng.choice(["for loop", "while loop", "iterator"]),
        "method": rng.choice(["getData", "processItem", "sendMessage"]),
        "query": rng.choice(["user_search", "report_gen", "analytics"]),
        "issue": rng.choice(["missing values", "encoding", "delimiter", "header"]),
        "n": str(rng.randint(2, 10)),
        "field_type": rng.choice(["date", "email", "amount", "address"]),
        "dataset": rng.choice(["sales_2024", "user_logs", "sensor_data"]),
        "metric": rng.choice(["revenue", "latency", "error_rate"]),
        "table": rng.choice(["users", "orders", "events"]),
        "constraint": rng.choice(["preserve formulas", "keep formatting", "validate types"]),
        "column": rng.choice(["price", "date", "category", "status"]),
        "schema": rng.choice(["JSON Schema", "Avro", "Protobuf"]),
        "dimension": rng.choice(["month", "category", "region"]),
        "group": rng.choice(["department", "product", "region"]),
        "condition": rng.choice(["date > 2024", "status = active", "amount > 100"]),
        "statistic": rng.choice(["average", "median", "sum"]),
        "window": rng.choice(["7 days", "30 days", "1 hour"]),
        "table_a": "orders", "table_b": "users", "key": "user_id",
        "distribution": rng.choice(["normal", "bimodal", "skewed"]),
        "doc_type": rng.choice(["technical", "legal", "financial", "academic"]),
        "paper": rng.choice(["ML paper", "survey", "whitepaper"]),
        "source": rng.choice(["meeting notes", "raw data", "email thread"]),
        "document": rng.choice(["spec.md", "report.pdf", "contract.docx"]),
        "contract_type": rng.choice(["NDA", "SaaS", "employment", "vendor"]),
        "commits": rng.choice(["last 50 commits", "v2.0 branch", "sprint-42"]),
        "pdf": rng.choice(["report.pdf", "manual.pdf", "paper.pdf"]),
        "report": rng.choice(["Q4 report", "annual review", "audit findings"]),
        "criteria": rng.choice(["date", "author", "topic", "priority"]),
        "meeting": rng.choice(["standup", "planning", "retro", "review"]),
        "topic": rng.choice(["LLM agents", "RAG systems", "vector databases", "fine-tuning"]),
        "tool_type": rng.choice(["vector DB", "LLM framework", "monitoring"]),
        "technology": rng.choice(["GraphQL", "gRPC", "REST", "WebSocket"]),
        "product": rng.choice(["DataSync", "CodeLens", "FlowKit"]),
        "practice": rng.choice(["CI/CD", "code review", "testing", "monitoring"]),
        "field": rng.choice(["MLOps", "DevOps", "data engineering"]),
        "framework": rng.choice(["LangChain", "LlamaIndex", "AutoGen"]),
        "use_case": rng.choice(["chatbot", "search", "summarization"]),
        "conference": rng.choice(["NeurIPS 2025", "ICML 2025", "ACL 2025"]),
        "industry": rng.choice(["fintech", "healthtech", "edtech"]),
        "tool": rng.choice(["Elasticsearch", "Redis", "Kafka"]),
        "regulation": rng.choice(["GDPR", "SOC2", "HIPAA"]),
        "ecosystem": rng.choice(["Python ML", "JS frontend", "Rust systems"]),
        "tool_a": "ToolA", "tool_b": "ToolB",
        "library": rng.choice(["axios", "requests", "lodash"]),
        "pattern": rng.choice(["*.log", "temp_*", "backup_*"]),
        "directory": rng.choice(["./data", "./output", "./logs"]),
        "format_a": rng.choice(["PNG", "CSV", "DOCX"]),
        "format_b": rng.choice(["JPEG", "JSON", "PDF"]),
        "rule": rng.choice(["by date", "by type", "by project"]),
        "archive_type": rng.choice(["zip", "tar.gz", "7z"]),
        "size": rng.choice(["10MB", "100MB", "1GB"]),
        "dir_a": "local", "dir_b": "remote",
        "file_type": rng.choice(["log", "csv", "json", "tmp"]),
        "attribute": rng.choice(["size", "date", "name", "extension"]),
        "subject": rng.choice(["performance", "security", "architecture"]),
        "article": rng.choice(["blog post", "newsletter", "whitepaper"]),
        "feedback": rng.choice(["too formal", "too long", "needs examples"]),
        "event": rng.choice(["product launch", "funding round", "partnership"]),
        "campaign": rng.choice(["summer sale", "product launch", "webinar"]),
        "content": rng.choice(["blog post", "documentation", "email"]),
        "audience": rng.choice(["developers", "executives", "students"]),
        "platform": rng.choice(["Twitter", "LinkedIn", "blog"]),
        "project": rng.choice(["migration", "redesign", "integration"]),
        "a": "Option A", "b": "Option B",
    }
    result = template
    for key, val in placeholders.items():
        result = result.replace("{" + key + "}", val)
    return result


def pick_action_type(strategy: dict, progress: float, rng: random.Random) -> str:
    """Pick an action type based on strategy and current progress (0-1)."""
    phases = strategy["phases"]
    n = len(phases)
    # Map progress to phase index
    phase_idx = min(int(progress * n), n - 1)
    # Blend current and adjacent phases
    weights = []
    action_pool = []
    for i, phase in enumerate(phases):
        dist = abs(i - phase_idx)
        w = max(0, 1.0 - dist * 0.4) * phase["weight"]
        for a in phase["actions"]:
            action_pool.append(a)
            weights.append(w)
    total = sum(weights)
    weights = [w / total for w in weights]
    return rng.choices(action_pool, weights=weights, k=1)[0]


def generate_candidates(chosen_type: str, domain: str, rng: random.Random) -> list[dict]:
    """Generate 2-5 candidate actions including the chosen one."""
    all_types = list(ACTION_COSTS.keys())
    n_extra = rng.randint(1, 4)

    candidates = [{
        "action_id": "a",
        "action_type": chosen_type,
        "target_type": TARGET_TYPES.get(chosen_type, ""),
        "target": f"{chosen_type}_target",
        "estimated_cost": ACTION_COSTS.get(chosen_type, 0.05) * rng.uniform(0.5, 1.5),
        "estimated_risk": ACTION_RISKS.get(chosen_type, 0.05) * rng.uniform(0.5, 1.5),
        "expected_info_gain": rng.uniform(0.1, 0.9),
        "is_destructive": chosen_type in DESTRUCTIVE_ACTIONS,
        "requires_external_call": chosen_type in {"call_api", "browse_web"},
        "requires_user_input": chosen_type == "ask_user",
    }]

    used_types = {chosen_type}
    for i in range(n_extra):
        alt_type = rng.choice([t for t in all_types if t not in used_types] or all_types)
        used_types.add(alt_type)
        candidates.append({
            "action_id": chr(ord("b") + i),
            "action_type": alt_type,
            "target_type": TARGET_TYPES.get(alt_type, ""),
            "target": f"{alt_type}_target",
            "estimated_cost": ACTION_COSTS.get(alt_type, 0.05) * rng.uniform(0.5, 1.5),
            "estimated_risk": ACTION_RISKS.get(alt_type, 0.05) * rng.uniform(0.5, 1.5),
            "expected_info_gain": rng.uniform(0.1, 0.9),
            "is_destructive": alt_type in DESTRUCTIVE_ACTIONS,
            "requires_external_call": alt_type in {"call_api", "browse_web"},
            "requires_user_input": alt_type == "ask_user",
        })
    return candidates


def simulate_trajectory(
    task_id: str,
    domain: str,
    strategy_name: str,
    seed: int,
    rng: random.Random,
) -> tuple[list[dict], dict]:
    """Simulate a complete trajectory.

    Returns (steps_as_dicts, final_result_as_dict).
    """
    strategy = STRATEGIES[strategy_name]
    traj_id = f"{task_id}_seed_{seed:02d}"

    # Determine trajectory length and outcome
    avg_steps = strategy["avg_steps"]
    num_steps = max(3, int(rng.gauss(avg_steps, avg_steps * 0.3)))
    num_steps = min(num_steps, 25)

    # Success probability adjusted by strategy and some randomness
    success_prob = strategy["success_bias"] + rng.uniform(-0.15, 0.15)
    will_succeed = rng.random() < success_prob

    # Simulate state evolution
    state = {
        "num_tool_calls": 0,
        "num_failed_tool_calls": 0,
        "num_file_reads": 0,
        "num_file_writes": 0,
        "num_commands": 0,
        "num_browser_actions": 0,
        "num_llm_calls": 0,
        "num_validations": 0,
        "has_plan": False,
        "has_observation": True,
        "has_artifact": False,
        "has_error": False,
        "validation_passed_so_far": False,
        "repeated_action_count": 0,
        "last_action_type": "",
        "last_error_type": "",
        "progress_score": 0.0,
        "uncertainty_score": 0.7,
        "risk_score": 0.0,
        "cost_so_far": 0.0,
    }

    steps = []
    total_cost = 0.0
    num_failed = 0
    last_action = ""

    for step_idx in range(num_steps):
        progress = step_idx / num_steps

        # Pick action
        action_type = pick_action_type(strategy, progress, rng)
        candidates = generate_candidates(action_type, domain, rng)
        chosen = candidates[0]  # First candidate is the chosen one

        # Determine observation
        # Failure probability increases if trajectory will fail
        step_fail_prob = 0.1 if will_succeed else 0.3
        # More failures near the end of failing trajectories
        if not will_succeed and progress > 0.6:
            step_fail_prob = 0.5

        step_succeeded = rng.random() > step_fail_prob
        obs_status = "success" if step_succeeded else rng.choice(["failure", "error"])
        error_type = ""
        if not step_succeeded:
            error_type = rng.choice([
                "schema_error", "file_not_found", "permission_denied",
                "timeout", "parse_error", "validation_error",
                "connection_error", "type_error", "value_error",
            ])
            num_failed += 1

        observation = {
            "status": obs_status,
            "summary": f"Step {step_idx}: {action_type} {'completed' if step_succeeded else 'failed'}",
            "error_type": error_type,
            "output_size": rng.randint(0, 5000) if step_succeeded else 0,
        }

        # Update state
        cost = ACTION_COSTS.get(action_type, 0.05) * rng.uniform(0.8, 1.2)
        total_cost += cost

        state["num_tool_calls"] += 1
        if not step_succeeded:
            state["num_failed_tool_calls"] += 1
        if action_type == "read_file":
            state["num_file_reads"] += 1
        elif action_type in ("write_file", "edit_file"):
            state["num_file_writes"] += 1
        elif action_type == "run_command":
            state["num_commands"] += 1
        elif action_type == "browse_web":
            state["num_browser_actions"] += 1
        if action_type in ("think", "plan", "search", "read_file", "read_doc"):
            state["num_llm_calls"] += 1
        if action_type == "validate":
            state["num_validations"] += 1
            if step_succeeded:
                state["validation_passed_so_far"] = True
        if action_type == "plan":
            state["has_plan"] = True
        if action_type in ("write_file", "generate_artifact"):
            state["has_artifact"] = True
        if not step_succeeded:
            state["has_error"] = True
            state["last_error_type"] = error_type
        if action_type == last_action:
            state["repeated_action_count"] += 1
        else:
            state["repeated_action_count"] = 0

        state["last_action_type"] = action_type
        state["cost_so_far"] = total_cost

        # Progress increases more for successful steps
        if step_succeeded:
            state["progress_score"] = min(1.0, state["progress_score"] + rng.uniform(0.05, 0.15))
        else:
            state["progress_score"] = min(1.0, state["progress_score"] + rng.uniform(0.0, 0.03))

        # Uncertainty decreases with info-gathering actions
        if action_type in ("read_file", "search", "read_doc", "browse_web") and step_succeeded:
            state["uncertainty_score"] = max(0.0, state["uncertainty_score"] - rng.uniform(0.05, 0.15))
        # Risk accumulates with destructive actions
        if action_type in DESTRUCTIVE_ACTIONS:
            state["risk_score"] = min(1.0, state["risk_score"] + rng.uniform(0.02, 0.08))

        # Build step record
        step_record = {
            "task_id": task_id,
            "trajectory_id": traj_id,
            "domain": domain,
            "step": step_idx,
            "state": dict(state),  # snapshot
            "candidate_actions": candidates,
            "chosen_action": chosen,
            "observation": observation,
            "final_success": None,
            "event_type": "step",
        }
        steps.append(step_record)
        last_action = action_type

    # Final result
    quality = 0.0
    if will_succeed:
        quality = rng.uniform(0.5, 1.0)
        # Higher quality for methodical strategies
        if strategy_name == "methodical":
            quality = min(1.0, quality + 0.1)
        elif strategy_name == "minimal":
            quality = max(0.0, quality - 0.2)

    final = {
        "task_id": task_id,
        "trajectory_id": traj_id,
        "domain": domain,
        "event_type": "final_result",
        "final_success": will_succeed,
        "quality_score": round(quality, 3),
        "human_accepted": will_succeed and rng.random() > 0.1,
        "total_cost": round(total_cost, 4),
        "total_steps": num_steps,
        "total_failed_tool_calls": num_failed,
        "failure_source": "natural",
    }

    return steps, final


def generate_domain_data(
    domain: str,
    num_tasks: int,
    trajectories_per_task: int,
    output_dir: Path,
    base_seed: int = 42,
):
    """Generate all trajectory data for one domain."""
    rng = random.Random(base_seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    all_records = []
    strategy_names = list(STRATEGIES.keys())

    for task_idx in range(num_tasks):
        task_id = generate_task_id(domain, task_idx)

        for traj_idx in range(trajectories_per_task):
            strategy = strategy_names[traj_idx % len(strategy_names)]
            seed = base_seed + task_idx * 100 + traj_idx
            traj_rng = random.Random(seed)

            steps, final = simulate_trajectory(task_id, domain, strategy, traj_idx, traj_rng)
            all_records.extend(steps)
            all_records.append(final)

    # Write to JSONL
    output_path = output_dir / f"{domain}.jsonl"
    with open(output_path, "w", encoding="utf-8") as f:
        for record in all_records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    # Stats
    n_trajs = num_tasks * trajectories_per_task
    n_success = sum(1 for r in all_records if r.get("event_type") == "final_result" and r["final_success"])
    n_fail = sum(1 for r in all_records if r.get("event_type") == "final_result" and not r["final_success"])
    n_steps = sum(1 for r in all_records if r.get("event_type") == "step")

    print(f"[{domain}] {num_tasks} tasks, {n_trajs} trajectories, {n_steps} steps")
    print(f"  Success: {n_success}, Failure: {n_fail}, Ratio: {n_success/(n_success+n_fail):.2f}")
    print(f"  Written to: {output_path}")

    return all_records


def main():
    parser = argparse.ArgumentParser(description="Generate trajectory training data")
    parser.add_argument("--domain", type=str, help="Single domain to generate")
    parser.add_argument("--all", action="store_true", help="Generate for all domains")
    parser.add_argument("--num-tasks", type=int, default=20, help="Tasks per domain")
    parser.add_argument("--num-tasks-per-domain", type=int, default=20)
    parser.add_argument("--trajectories-per-task", type=int, default=5)
    parser.add_argument("--output-dir", type=str, default="data/raw")
    parser.add_argument("--seed", type=int, default=42)

    args = parser.parse_args()
    output_dir = Path(args.output_dir)

    domains = list(TASK_TEMPLATES.keys()) if args.all else [args.domain]
    if not args.all and not args.domain:
        parser.error("Specify --domain or --all")

    num_tasks = args.num_tasks_per_domain if args.all else args.num_tasks

    for domain in domains:
        generate_domain_data(
            domain=domain,
            num_tasks=num_tasks,
            trajectories_per_task=args.trajectories_per_task,
            output_dir=output_dir,
            base_seed=args.seed + hash(domain) % 10000,
        )


if __name__ == "__main__":
    main()
