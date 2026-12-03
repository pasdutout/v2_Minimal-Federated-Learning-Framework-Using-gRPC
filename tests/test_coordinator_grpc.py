from collections.abc import Iterator

import grpc
import pytest

from proto import federated_learning_pb2 as pb2
from proto import federated_learning_pb2_grpc as pb2_grpc
from src.coordinator.server import create_server


@pytest.fixture
def coordinator_stub() -> Iterator[pb2_grpc.CoordinatorServiceStub]:
    server, port = create_server("127.0.0.1:0")
    server.start()
    channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(channel).result(timeout=5)
    try:
        yield pb2_grpc.CoordinatorServiceStub(channel)
    finally:
        channel.close()
        server.stop(grace=0).wait()


def test_grpc_job_lifecycle_pulls_tasks_and_aggregates_results(
    coordinator_stub: pb2_grpc.CoordinatorServiceStub,
):
    coordinator_stub.RegisterParticipant(
        pb2.RegisterParticipantRequest(participant_id="A")
    )
    coordinator_stub.RegisterParticipant(
        pb2.RegisterParticipantRequest(participant_id="B")
    )

    created = coordinator_stub.CreateJob(
        pb2.CreateJobRequest(job_id="JOB_1")
    )
    assert created.status == pb2.JOB_STATUS_CREATED

    before_start = coordinator_stub.GetTrainingStatus(
        pb2.GetTrainingStatusRequest(job_id="JOB_1")
    )
    assert before_start.status == pb2.JOB_STATUS_CREATED
    assert not before_start.HasField("global_parameter")

    started = coordinator_stub.StartTraining(
        pb2.StartTrainingRequest(job_id="JOB_1")
    )
    assert started.status == pb2.JOB_STATUS_RUNNING

    task_a = coordinator_stub.GetTrainingTask(
        pb2.GetTrainingTaskRequest(participant_id="A")
    )
    task_b = coordinator_stub.GetTrainingTask(
        pb2.GetTrainingTaskRequest(participant_id="B")
    )
    assert task_a.WhichOneof("assignment") == "task"
    assert task_a.task.participant_id == "A"
    assert task_b.WhichOneof("assignment") == "task"
    assert task_b.task.participant_id == "B"

    no_task = coordinator_stub.GetTrainingTask(
        pb2.GetTrainingTaskRequest(participant_id="A")
    )
    assert no_task.WhichOneof("assignment") == "no_task"

    coordinator_stub.SubmitTrainingResult(
        pb2.SubmitTrainingResultRequest(
            participant_id="A",
            task_id=task_a.task.task_id,
            local_parameter=10,
            sample_count=1,
        )
    )
    incomplete = coordinator_stub.GetTrainingStatus(
        pb2.GetTrainingStatusRequest(job_id="JOB_1")
    )
    assert incomplete.status == pb2.JOB_STATUS_RUNNING
    assert not incomplete.HasField("global_parameter")

    coordinator_stub.SubmitTrainingResult(
        pb2.SubmitTrainingResultRequest(
            participant_id="B",
            task_id=task_b.task.task_id,
            local_parameter=25,
            sample_count=2,
        )
    )
    completed = coordinator_stub.GetTrainingStatus(
        pb2.GetTrainingStatusRequest(job_id="JOB_1")
    )
    assert completed.status == pb2.JOB_STATUS_COMPLETED
    assert completed.global_parameter == 20


def test_grpc_rejects_duplicate_registration_and_invalid_result(
    coordinator_stub: pb2_grpc.CoordinatorServiceStub,
):
    registration = pb2.RegisterParticipantRequest(participant_id="A")
    coordinator_stub.RegisterParticipant(registration)
    with pytest.raises(grpc.RpcError) as duplicate_participant:
        coordinator_stub.RegisterParticipant(registration)
    assert duplicate_participant.value.code() == grpc.StatusCode.ALREADY_EXISTS

    coordinator_stub.CreateJob(pb2.CreateJobRequest(job_id="JOB_1"))
    coordinator_stub.StartTraining(pb2.StartTrainingRequest(job_id="JOB_1"))
    task = coordinator_stub.GetTrainingTask(
        pb2.GetTrainingTaskRequest(participant_id="A")
    ).task

    with pytest.raises(grpc.RpcError) as invalid_result:
        coordinator_stub.SubmitTrainingResult(
            pb2.SubmitTrainingResultRequest(
                participant_id="A",
                task_id=task.task_id,
                local_parameter=10,
                sample_count=0,
            )
        )
    assert invalid_result.value.code() == grpc.StatusCode.INVALID_ARGUMENT


def test_grpc_requires_participant_before_starting_job(
    coordinator_stub: pb2_grpc.CoordinatorServiceStub,
):
    coordinator_stub.CreateJob(pb2.CreateJobRequest(job_id="JOB_1"))

    with pytest.raises(grpc.RpcError) as error:
        coordinator_stub.StartTraining(
            pb2.StartTrainingRequest(job_id="JOB_1")
        )

    assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION


def test_grpc_rejects_results_from_the_wrong_participant(
    coordinator_stub: pb2_grpc.CoordinatorServiceStub,
):
    coordinator_stub.RegisterParticipant(
        pb2.RegisterParticipantRequest(participant_id="A")
    )
    coordinator_stub.RegisterParticipant(
        pb2.RegisterParticipantRequest(participant_id="B")
    )
    coordinator_stub.CreateJob(pb2.CreateJobRequest(job_id="JOB_1"))
    coordinator_stub.StartTraining(pb2.StartTrainingRequest(job_id="JOB_1"))
    task = coordinator_stub.GetTrainingTask(
        pb2.GetTrainingTaskRequest(participant_id="A")
    ).task

    with pytest.raises(grpc.RpcError) as error:
        coordinator_stub.SubmitTrainingResult(
            pb2.SubmitTrainingResultRequest(
                participant_id="B",
                task_id=task.task_id,
                local_parameter=10,
                sample_count=1,
            )
        )

    assert error.value.code() == grpc.StatusCode.PERMISSION_DENIED
