"""Trajectory recorder - writes step records and final results to JSONL."""

from __future__ import annotations

import json
from pathlib import Path

from .schema import StepRecord, FinalResult


class TrajectoryRecorder:
    """Records trajectory steps to a JSONL file."""

    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._file_handles: dict[str, object] = {}

    def _get_file(self, trajectory_id: str):
        # Group by task_id prefix
        task_id = trajectory_id.rsplit("_seed_", 1)[0] if "_seed_" in trajectory_id else trajectory_id
        filename = f"{task_id}.jsonl"
        path = self.output_dir / filename
        if filename not in self._file_handles:
            self._file_handles[filename] = open(path, "a", encoding="utf-8")
        return self._file_handles[filename]

    def record_step(self, step: StepRecord):
        f = self._get_file(step.trajectory_id)
        f.write(step.to_json() + "\n")
        f.flush()

    def record_final(self, result: FinalResult):
        f = self._get_file(result.trajectory_id)
        f.write(result.to_json() + "\n")
        f.flush()

    def close(self):
        for f in self._file_handles.values():
            f.close()
        self._file_handles.clear()


def write_trajectory(
    output_path: str | Path,
    steps: list[StepRecord],
    final: FinalResult,
):
    """Write a complete trajectory (steps + final result) to a JSONL file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for step in steps:
            f.write(step.to_json() + "\n")
        f.write(final.to_json() + "\n")
