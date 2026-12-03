import math
import threading

import grpc

from proto import federated_learning_pb2 as pb2
from proto import federated_learning_pb2_grpc as pb2_grpc
from src.coordinator.aggregation import sample_weighted_average
from src.models.training_job import TrainingJob, TrainingJobStatus
from src.models.training_result import TrainingResult
from src.models.training_task import TrainingTask


_STATUS_TO_PROTO = {
    TrainingJobStatus.CREATED: pb2.JOB_STATUS_CREATED,
    TrainingJobStatus.RUNNING: pb2.JOB_STATUS_RUNNING,
    TrainingJobStatus.COMPLETED: pb2.JOB_STATUS_COMPLETED,
    TrainingJobStatus.FAILED: pb2.JOB_STATUS_FAILED,
}


class CoordinatorGrpcService(pb2_grpc.CoordinatorServiceServicer):
    def __init__(self) -> None:
        self._participants: dict[str, None] = {}
        self._jobs: dict[str, TrainingJob] = {}
        self._claimed_task_ids: set[str] = set()
        self._lock = threading.RLock()

    def RegisterParticipant(self, request, context):
        participant_id = request.participant_id.strip()
        if not participant_id:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Participant ID must not be empty",
            )

        with self._lock:
            if participant_id in self._participants:
                context.abort(
                    grpc.StatusCode.ALREADY_EXISTS,
                    f"Participant {participant_id} is already registered",
                )
            self._participants[participant_id] = None

        return pb2.RegisterParticipantResponse(participant_id=participant_id)

    def CreateJob(self, request, context):
        job_id = request.job_id.strip()
        if not job_id:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Job ID must not be empty",
            )

        parameter_name = request.parameter_name.strip() or "w"
        with self._lock:
            if job_id in self._jobs:
                context.abort(
                    grpc.StatusCode.ALREADY_EXISTS,
                    f"Job {job_id} already exists",
                )

            job = TrainingJob(job_id=job_id, parameter_name=parameter_name)
            self._jobs[job_id] = job

        return pb2.CreateJobResponse(
            job_id=job.job_id,
            status=_STATUS_TO_PROTO[job.status],
        )

    def StartTraining(self, request, context):
        job_id = request.job_id.strip()
        if not job_id:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Job ID must not be empty",
            )

        with self._lock:
            job = self._get_job(job_id, context)
            if job.status is not TrainingJobStatus.CREATED:
                context.abort(
                    grpc.StatusCode.FAILED_PRECONDITION,
                    f"Job {job_id} has already been started",
                )
            if not self._participants:
                context.abort(
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "At least one participant is required",
                )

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

        return pb2.StartTrainingResponse(
            job_id=job.job_id,
            status=_STATUS_TO_PROTO[job.status],
        )

    def GetTrainingTask(self, request, context):
        participant_id = request.participant_id.strip()
        if not participant_id:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Participant ID must not be empty",
            )

        with self._lock:
            if participant_id not in self._participants:
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    f"Unknown participant {participant_id}",
                )

            for job in self._jobs.values():
                for task in job.tasks:
                    if (
                        task.participant_id == participant_id
                        and task.task_id not in self._claimed_task_ids
                        and task.task_id not in job.results
                    ):
                        self._claimed_task_ids.add(task.task_id)
                        response = pb2.GetTrainingTaskResponse()
                        response.task.CopyFrom(
                            pb2.TrainingTask(
                                task_id=task.task_id,
                                job_id=task.job_id,
                                participant_id=task.participant_id,
                                parameter_name=task.parameter_name,
                            )
                        )
                        return response

        response = pb2.GetTrainingTaskResponse()
        response.no_task.SetInParent()
        return response

    def SubmitTrainingResult(self, request, context):
        participant_id = request.participant_id.strip()
        task_id = request.task_id.strip()
        if not participant_id or not task_id:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Participant ID and task ID must not be empty",
            )
        if request.sample_count <= 0:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Training result sample count must be positive",
            )
        if not math.isfinite(request.local_parameter):
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Training result parameter must be finite",
            )

        with self._lock:
            job, task = self._find_task(task_id, context)
            if task.participant_id != participant_id:
                context.abort(
                    grpc.StatusCode.PERMISSION_DENIED,
                    f"Task {task_id} is assigned to another participant",
                )
            if task_id not in self._claimed_task_ids:
                context.abort(
                    grpc.StatusCode.FAILED_PRECONDITION,
                    f"Task {task_id} must be retrieved before submitting a result",
                )
            if task_id in job.results:
                context.abort(
                    grpc.StatusCode.ALREADY_EXISTS,
                    f"Result for task {task_id} has already been submitted",
                )

            job.results[task_id] = TrainingResult(
                participant_id=participant_id,
                task_id=task_id,
                local_parameter=request.local_parameter,
                sample_count=request.sample_count,
            )

            if len(job.results) == len(job.tasks):
                job.global_parameter = sample_weighted_average(
                    job.results[task.task_id] for task in job.tasks
                )
                job.status = TrainingJobStatus.COMPLETED

        return pb2.SubmitTrainingResultResponse(task_id=task_id)

    def GetTrainingStatus(self, request, context):
        job_id = request.job_id.strip()
        if not job_id:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Job ID must not be empty",
            )

        with self._lock:
            job = self._get_job(job_id, context)
            response = pb2.GetTrainingStatusResponse(
                job_id=job.job_id,
                status=_STATUS_TO_PROTO[job.status],
            )
            if job.global_parameter is not None:
                response.global_parameter = job.global_parameter
            return response

    def _get_job(self, job_id: str, context) -> TrainingJob:
        job = self._jobs.get(job_id)
        if job is None:
            context.abort(
                grpc.StatusCode.NOT_FOUND,
                f"Unknown job {job_id}",
            )
        return job

    def _find_task(self, task_id: str, context) -> tuple[TrainingJob, TrainingTask]:
        for job in self._jobs.values():
            for task in job.tasks:
                if task.task_id == task_id:
                    return job, task
        context.abort(
            grpc.StatusCode.NOT_FOUND,
            f"Unknown task {task_id}",
        )
