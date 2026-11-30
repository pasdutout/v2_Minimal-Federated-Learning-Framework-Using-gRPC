import math

from src.models.training_job import TrainingJob, TrainingJobStatus
from src.models.training_result import TrainingResult
from src.models.training_task import TrainingTask
from src.participant.participant_service import Participant


class Coordinator:
    def __init__(self):
        self._participants: dict[str, Participant] = {}
        self._jobs: dict[str, TrainingJob] = {}

    def register_participant(self, participant: Participant) -> None:
        if participant.participant_id in self._participants:
            raise ValueError(f"Participant {participant.participant_id} is already registered")
        self._participants[participant.participant_id] = participant

    def create_training_job(
        self, job_id: str, parameter_name: str = "w"
    ) -> TrainingJob:
        if not job_id:
            raise ValueError("Job ID must not be empty")
        if job_id in self._jobs:
            raise ValueError(f"Job {job_id} already exists")
        if not parameter_name:
            raise ValueError("Parameter name must not be empty")
        job = TrainingJob(job_id=job_id, parameter_name=parameter_name)
        self._jobs[job_id] = job
        return job

    def start_training(self, job_id: str) -> TrainingJob:
        job = self._get_job(job_id)
        if job.status is not TrainingJobStatus.CREATED:
            raise ValueError(f"Job {job_id} has already been started")
        if not self._participants:
            raise ValueError("At least one participant is required")

        job.tasks = [
            TrainingTask(
                task_id=f"{job_id}_TASK_{participant_id}",
                job_id=job_id,
                participant_id=participant_id,
                parameter_name=job.parameter_name,
            )
            for participant_id in self._participants
        ]
        job.status = TrainingJobStatus.RUNNING

        try:
            for task in job.tasks:
                participant = self._participants[task.participant_id]
                self.collect_result(participant.execute_task(task))
            self.aggregate_results(job_id)
        finally:
            if job.status is TrainingJobStatus.RUNNING:
                job.status = TrainingJobStatus.FAILED

        return job

    def collect_result(self, result: TrainingResult) -> None:
        job, task = self._find_task(result.task_id)
        if result.participant_id not in self._participants:
            raise ValueError(f"Unknown participant {result.participant_id}")
        if task.participant_id != result.participant_id:
            raise ValueError(f"Task {task.task_id} is assigned to another participant")
        if result.task_id in job.results:
            raise ValueError(f"Result for task {result.task_id} has already been submitted")
        if result.sample_count <= 0:
            raise ValueError("Training result sample count must be positive")
        if not math.isfinite(result.local_parameter):
            raise ValueError("Training result parameter must be finite")
        job.results[result.task_id] = result

    def aggregate_results(self, job_id: str) -> float:
        job = self._get_job(job_id)
        if not job.tasks:
            raise ValueError("No tasks exist for this job")
        if len(job.results) != len(job.tasks):
            raise ValueError("Cannot aggregate until all task results are collected")
        total_samples = sum(
            job.results[task.task_id].sample_count for task in job.tasks
        )
        weighted_sum = sum(
            job.results[task.task_id].local_parameter
            * job.results[task.task_id].sample_count
            for task in job.tasks
        )
        job.global_parameter = weighted_sum / total_samples
        job.status = TrainingJobStatus.COMPLETED
        return job.global_parameter

    def get_training_status(self, job_id: str) -> TrainingJob:
        return self._get_job(job_id)

    def _get_job(self, job_id: str) -> TrainingJob:
        if job_id not in self._jobs:
            raise ValueError(f"Unknown job {job_id}")
        return self._jobs[job_id]

    def _find_task(self, task_id: str) -> tuple[TrainingJob, TrainingTask]:
        for job in self._jobs.values():
            for task in job.tasks:
                if task.task_id == task_id:
                    return job, task
        raise ValueError(f"Unknown task {task_id}")
