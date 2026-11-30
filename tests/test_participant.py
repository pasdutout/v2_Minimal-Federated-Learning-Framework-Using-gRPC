import pytest

from src.models.participant import ParticipantStatus
from src.models.training_task import TrainingTask
from src.models.training_result import TrainingResult
from src.participant.participant_service import Participant


def test_participant_calculates_local_parameter_and_returns_to_idle():
    participant = Participant("A", (8, 12))
    task = TrainingTask("TASK_1", "JOB_1", "A", "w")
    result = participant.execute_task(task)
    assert result == TrainingResult("A", "TASK_1", 10, 2)
    assert result.sample_count == 2
    assert participant.status == ParticipantStatus.IDLE


def test_participant_rejects_empty_local_data():
    with pytest.raises(ValueError, match="must not be empty"):
        Participant("A", ())


def test_participant_rejects_task_assigned_to_another_participant():
    participant = Participant("A", (10,))
    task = TrainingTask("TASK_1", "JOB_1", "B", "w")

    with pytest.raises(ValueError, match="not assigned"):
        participant.execute_task(task)

    assert participant.status == ParticipantStatus.IDLE
