from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import grpc
import pytest

from proto import federated_learning_pb2 as pb2
from proto import federated_learning_pb2_grpc as pb2_grpc
from src.coordinator.server import create_server
from src.participant.grpc_client import run_participant
from src.participant.participant_service import Participant


@pytest.fixture
def coordinator(
) -> Iterator[tuple[pb2_grpc.CoordinatorServiceStub, str]]:
    server, port = create_server("127.0.0.1:0")
    server.start()
    address = f"127.0.0.1:{port}"
    channel = grpc.insecure_channel(address)
    grpc.channel_ready_future(channel).result(timeout=5)
    try:
        yield pb2_grpc.CoordinatorServiceStub(channel), address
    finally:
        channel.close()
        server.stop(grace=0).wait()


def test_participant_pulls_task_computes_local_mean_and_submits_result(
    coordinator: tuple[pb2_grpc.CoordinatorServiceStub, str],
):
    stub, address = coordinator
    stub.RegisterParticipant(
        pb2.RegisterParticipantRequest(participant_id="A")
    )
    stub.CreateJob(pb2.CreateJobRequest(job_id="JOB_1"))
    stub.StartTraining(pb2.StartTrainingRequest(job_id="JOB_1"))

    result = run_participant(
        Participant("A", (10, 20)),
        coordinator_address=address,
        poll_interval=0.01,
    )

    assert result.local_parameter == 15
    assert result.sample_count == 2
    status = stub.GetTrainingStatus(
        pb2.GetTrainingStatusRequest(job_id="JOB_1")
    )
    assert status.status == pb2.JOB_STATUS_COMPLETED
    assert status.global_parameter == 15


def test_participant_waits_for_registration_and_job_to_start(
    coordinator: tuple[pb2_grpc.CoordinatorServiceStub, str],
):
    stub, address = coordinator
    with ThreadPoolExecutor(max_workers=1) as executor:
        result_future = executor.submit(
            run_participant,
            Participant("A", (10, 20, 30)),
            address,
            0.01,
        )
        stub.RegisterParticipant(
            pb2.RegisterParticipantRequest(participant_id="A")
        )
        stub.CreateJob(pb2.CreateJobRequest(job_id="JOB_1"))
        stub.StartTraining(pb2.StartTrainingRequest(job_id="JOB_1"))

        result = result_future.result(timeout=5)

    assert result.local_parameter == 20
    assert result.sample_count == 3
    status = stub.GetTrainingStatus(
        pb2.GetTrainingStatusRequest(job_id="JOB_1")
    )
    assert status.status == pb2.JOB_STATUS_COMPLETED
    assert status.global_parameter == 20


@pytest.mark.parametrize("poll_interval", (0, -1, float("inf"), float("nan")))
def test_participant_rejects_invalid_poll_interval(poll_interval: float):
    with pytest.raises(ValueError, match="positive finite"):
        run_participant(
            Participant("A", (10,)),
            coordinator_address="127.0.0.1:1",
            poll_interval=poll_interval,
        )
