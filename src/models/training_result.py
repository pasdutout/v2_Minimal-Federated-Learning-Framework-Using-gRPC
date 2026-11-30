from dataclasses import dataclass


@dataclass(frozen=True)
class TrainingResult:
    participant_id: str
    task_id: str
    local_parameter: float
    sample_count: int
