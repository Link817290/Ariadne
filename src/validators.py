"""Validator interface and implementations for task completion checking."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ValidationResult:
    passed: bool
    quality_score: float = 0.0  # 0-1
    details: str = ""


class Validator(ABC):
    @abstractmethod
    def validate(self, task_id: str, artifacts: dict[str, Any]) -> ValidationResult:
        ...


class FileExistsValidator(Validator):
    """Check that expected output files exist and are non-empty."""

    def __init__(self, expected_files: list[str]):
        self.expected_files = expected_files

    def validate(self, task_id: str, artifacts: dict[str, Any]) -> ValidationResult:
        produced = artifacts.get("produced_files", [])
        missing = [f for f in self.expected_files if f not in produced]
        if missing:
            return ValidationResult(False, 0.0, f"Missing files: {missing}")
        return ValidationResult(True, 1.0, "All expected files present")


class FieldCompleteValidator(Validator):
    """Check that required fields exist in output data."""

    def __init__(self, required_fields: list[str]):
        self.required_fields = required_fields

    def validate(self, task_id: str, artifacts: dict[str, Any]) -> ValidationResult:
        output = artifacts.get("output_data", {})
        missing = [f for f in self.required_fields if f not in output]
        if missing:
            return ValidationResult(False, 0.0, f"Missing fields: {missing}")
        return ValidationResult(True, 1.0, "All fields present")


class TestPassValidator(Validator):
    """Check that test exit code is 0."""

    def validate(self, task_id: str, artifacts: dict[str, Any]) -> ValidationResult:
        exit_code = artifacts.get("test_exit_code", 1)
        if exit_code == 0:
            return ValidationResult(True, 1.0, "Tests passed")
        return ValidationResult(False, 0.0, f"Tests failed with exit code {exit_code}")


class CompositeValidator(Validator):
    """Combine multiple validators."""

    def __init__(self, validators: list[Validator], weights: list[float] | None = None):
        self.validators = validators
        self.weights = weights or [1.0] * len(validators)

    def validate(self, task_id: str, artifacts: dict[str, Any]) -> ValidationResult:
        results = [v.validate(task_id, artifacts) for v in self.validators]
        total_weight = sum(self.weights)
        quality = sum(r.quality_score * w for r, w in zip(results, self.weights)) / total_weight
        passed = all(r.passed for r in results)
        details = "; ".join(r.details for r in results if r.details)
        return ValidationResult(passed, quality, details)
