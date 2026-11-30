import pytest

from src.coordinator.coordinator import Coordinator
from src.models.training_job import TrainingJobStatus
from src.models.training_result import TrainingResult
from src.participant.participant_service import Participant


def configured_coordinator() -> Coordinator:
    coordinator = Coordinator()
    coordinator.register_participant(Participant("A", (10,)))
    coordinator.register_participant(Participant("B", (20,)))
    coordinator.register_participant(Participant("C", (30,)))
    return coordinator


def test_job_creation_is_separate_from_start_and_averages_updates():
    coordinator = configured_coordinator()
    job = coordinator.create_training_job("JOB_001")

    assert job.status == TrainingJobStatus.CREATED
    assert job.tasks == []
    assert job.results == {}
    assert job.global_parameter is None

    completed_job = coordinator.start_training(job.job_id)

    assert completed_job.status == TrainingJobStatus.COMPLETED
    assert completed_job.global_parameter == 20
    assert [
        completed_job.results[task.task_id].local_parameter
        for task in completed_job.tasks
    ] == [10, 20, 30]
    assert coordinator.get_training_status(job.job_id) is completed_job


def test_aggregation_weights_local_parameters_by_sample_count():
    coordinator = Coordinator()
    coordinator.register_participant(Participant("A", (10,)))
    coordinator.register_participant(Participant("B", (20, 30)))
    coordinator.register_participant(Participant("C", (40, 50, 60)))

    job = coordinator.create_training_job("JOB_WEIGHTED")
    coordinator.start_training(job.job_id)

    assert [
        job.results[task.task_id].sample_count for task in job.tasks
    ] == [1, 2, 3]
    assert [
        job.results[task.task_id].local_parameter for task in job.tasks
    ] == [10, 25, 50]
    assert job.global_parameter == 35


def test_registration_and_result_validation():
    coordinator = Coordinator()
    coordinator.register_participant(Participant("A", (10,)))
    with pytest.raises(ValueError, match="already registered"):
        coordinator.register_participant(Participant("A", (20,)))

    job = coordinator.create_training_job("JOB_1")
    coordinator.start_training(job.job_id)
    task = job.tasks[0]
    with pytest.raises(ValueError, match="Unknown participant"):
        coordinator.collect_result(TrainingResult("B", task.task_id, 2, 1))
    with pytest.raises(ValueError, match="Unknown task"):
        coordinator.collect_result(TrainingResult("A", "UNKNOWN", 2, 1))


def test_duplicate_result_and_start_without_participants():
    coordinator = configured_coordinator()
    job = coordinator.start_training(coordinator.create_training_job("JOB_1").job_id)
    task = job.tasks[0]
    result = job.results[task.task_id]
    with pytest.raises(ValueError, match="already been submitted"):
        coordinator.collect_result(result)

    empty = Coordinator()
    empty_job = empty.create_training_job("JOB_2")
    with pytest.raises(ValueError, match="At least one participant"):
        empty.start_training(empty_job.job_id)


def test_starting_a_job_twice_is_rejected():
    coordinator = configured_coordinator()
    job = coordinator.create_training_job("JOB_1")
    coordinator.start_training(job.job_id)

    with pytest.raises(ValueError, match="already been started"):
        coordinator.start_training(job.job_id)
