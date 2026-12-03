from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import grpc

from proto import federated_learning_pb2 as pb2
from proto import federated_learning_pb2_grpc as pb2_grpc
from src.coordinator.server import create_server
from src.management.grpc_client import ManagementClient, run_cli
from src.participant.grpc_client import run_participant
from src.participant.participant_service import Participant


def test_management_client_and_participants_complete_grpc_job(
) -> None:
    server, port = create_server("127.0.0.1:0")
    server.start()
    address = f"127.0.0.1:{port}"
    channel = grpc.insecure_channel(address)
    grpc.channel_ready_future(channel).result(timeout=5)
    client = ManagementClient(pb2_grpc.CoordinatorServiceStub(channel))
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            participant_a = executor.submit(
                run_participant,
                Participant("A", (10,)),
                address,
                0.01,
            )
            participant_b = executor.submit(
                run_participant,
                Participant("B", (20, 30)),
                address,
                0.01,
            )

            client.register_participant("A")
            client.register_participant("B")
            created = client.create_job("JOB_1")
            assert created.status == pb2.JOB_STATUS_CREATED
            started = client.start_training("JOB_1")
            assert started.status == pb2.JOB_STATUS_RUNNING

            assert participant_a.result(timeout=5).local_parameter == 10
            assert participant_b.result(timeout=5).local_parameter == 25

        status = client.get_training_status("JOB_1")
        assert status.status == pb2.JOB_STATUS_COMPLETED
        assert status.global_parameter == 20
    finally:
        channel.close()
        server.stop(grace=0).wait()


def test_management_cli_keeps_job_creation_and_start_separate(
) -> None:
    server, port = create_server("127.0.0.1:0")
    server.start()
    channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(channel).result(timeout=5)
    client = ManagementClient(pb2_grpc.CoordinatorServiceStub(channel))
    inputs = iter(
        (
            "A",
            "",
            "create",
            "JOB_CLI",
            "",
            "start",
            "JOB_CLI",
            "status",
            "JOB_CLI",
            "quit",
        )
    )
    outputs: list[str] = []
    try:
        run_cli(client, lambda _prompt: next(inputs), outputs.append)
        status = client.get_training_status("JOB_CLI")
    finally:
        channel.close()
        server.stop(grace=0).wait()

    assert "Job JOB_CLI created with status CREATED." in outputs
    assert "Job JOB_CLI started with status RUNNING." in outputs
    assert "Job JOB_CLI status: RUNNING." in outputs
    assert status.status == pb2.JOB_STATUS_RUNNING
