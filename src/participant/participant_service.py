import math
from collections.abc import Iterable

from src.models.participant import ParticipantInfo, ParticipantStatus
from src.models.training_result import TrainingResult
from src.models.training_task import TrainingTask


class Participant:
    def __init__(
        self, participant_id: str, local_data: Iterable[int | float]
    ):
        if not participant_id:
            raise ValueError("Participant ID must not be empty")
        self._local_data = tuple(local_data)
        if not self._local_data:
            raise ValueError("Participant local data must not be empty")
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in self._local_data
        ):
            raise ValueError("Participant local data must contain finite numbers")
        self.info = ParticipantInfo(participant_id)

    @property
    def participant_id(self) -> str:
        return self.info.participant_id

    @property
    def status(self) -> ParticipantStatus:
        return self.info.status

    def execute_task(self, task: TrainingTask) -> TrainingResult:
        if task.participant_id != self.participant_id:
            raise ValueError(
                f"Task {task.task_id} is not assigned to participant {self.participant_id}"
            )
        self.info.status = ParticipantStatus.BUSY
        try:
            local_parameter = sum(self._local_data) / len(self._local_data)
            return TrainingResult(
                self.participant_id,
                task.task_id,
                local_parameter,
                len(self._local_data),
            )
        finally:
            self.info.status = ParticipantStatus.IDLE
