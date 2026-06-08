"""Data schema definitions for trajectory recording."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional
import json
import time


class Domain(str, Enum):
    CODE = "code"
    DATA = "data"
    DOCS = "docs"
    RESEARCH = "research"
    FILE_OPS = "file_ops"
    WRITING = "writing"
    API_TOOL = "api_tool"
    MULTIMODAL = "multimodal"


class ActionType(str, Enum):
    THINK = "think"
    PLAN = "plan"
    ASK_USER = "ask_user"
    SEARCH = "search"
    READ_FILE = "read_file"
    WRITE_FILE = "write_file"
    EDIT_FILE = "edit_file"
    RUN_COMMAND = "run_command"
    CALL_API = "call_api"
    BROWSE_WEB = "browse_web"
    READ_DOC = "read_doc"
    EXTRACT_DATA = "extract_data"
    TRANSFORM_DATA = "transform_data"
    GENERATE_ARTIFACT = "generate_artifact"
    VALIDATE = "validate"
    DEBUG = "debug"
    RETRY = "retry"
    SUMMARIZE = "summarize"
    FINISH = "finish"


class FailureSource(str, Enum):
    NATURAL = "natural"
    INJECTED = "injected"
    ADVERSARIAL = "adversarial"


@dataclass
class CandidateAction:
    action_id: str
    action_type: str
    target_type: str = ""
    target: str = ""
    command: str = ""
    description: str = ""
    estimated_cost: float = 0.0
    estimated_risk: float = 0.0
    expected_info_gain: float = 0.0
    is_destructive: bool = False
    requires_external_call: bool = False
    requires_user_input: bool = False


@dataclass
class Observation:
    status: str  # "success" | "failure" | "error" | "timeout"
    summary: str = ""
    error_type: str = ""
    output_size: int = 0


@dataclass
class State:
    num_tool_calls: int = 0
    num_failed_tool_calls: int = 0
    num_file_reads: int = 0
    num_file_writes: int = 0
    num_commands: int = 0
    num_browser_actions: int = 0
    num_llm_calls: int = 0
    num_validations: int = 0
    has_plan: bool = False
    has_observation: bool = True
    has_artifact: bool = False
    has_error: bool = False
    validation_passed_so_far: bool = False
    repeated_action_count: int = 0
    last_action_type: str = ""
    last_error_type: str = ""
    progress_score: float = 0.0
    uncertainty_score: float = 0.5
    risk_score: float = 0.0
    cost_so_far: float = 0.0


@dataclass
class StepRecord:
    task_id: str
    trajectory_id: str
    domain: str
    step: int
    state: State
    candidate_actions: list[CandidateAction]
    chosen_action: CandidateAction
    observation: Observation
    final_success: Optional[bool] = None
    timestamp: float = field(default_factory=time.time)
    # ReAct-style reasoning (AgentPRM/ADP inspired)
    reasoning: str = ""
    # Step-level reward: +1.0 (good), 0.0 (neutral), -1.0 (bad)
    step_reward: float = 0.0
    # Raw input context the agent saw before acting
    input_context: str = ""
    # Raw tool output (truncated)
    output_raw: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["event_type"] = "step"
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


@dataclass
class FinalResult:
    task_id: str
    trajectory_id: str
    domain: str
    final_success: bool
    quality_score: float = 0.0
    human_accepted: bool = False
    total_cost: float = 0.0
    total_steps: int = 0
    total_failed_tool_calls: int = 0
    failure_source: str = "natural"
    timestamp: float = field(default_factory=time.time)
    # Execution strategy (methodical/aggressive/minimal/time_pressure)
    strategy: str = ""
    # Constraint profile (full/no_validator/limited_tools/wrong_hints/time_pressure)
    constraint_profile: str = "full"
    # SWE-bench style: did test suite pass
    test_suite_passed: bool = False
    # Failure category (wrong_fix/incomplete/broke_other/timeout/null)
    failure_category: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["event_type"] = "final_result"
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)
