from dataclasses import dataclass


@dataclass(frozen=True)
class TrainingTask:
    task_id: str
    job_id: str
    participant_id: str
    parameter_name: str
