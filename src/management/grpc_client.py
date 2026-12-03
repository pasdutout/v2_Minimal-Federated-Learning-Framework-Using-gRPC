import argparse
import sys
from collections.abc import Callable

import grpc

from proto import federated_learning_pb2 as pb2
from proto import federated_learning_pb2_grpc as pb2_grpc


_STATUS_NAMES = {
    pb2.JOB_STATUS_CREATED: "CREATED",
    pb2.JOB_STATUS_RUNNING: "RUNNING",
    pb2.JOB_STATUS_COMPLETED: "COMPLETED",
    pb2.JOB_STATUS_FAILED: "FAILED",
}


class ManagementClient:
    def __init__(self, stub: pb2_grpc.CoordinatorServiceStub) -> None:
        self._stub = stub

    def register_participant(self, participant_id: str):
        return self._stub.RegisterParticipant(
            pb2.RegisterParticipantRequest(participant_id=participant_id),
            timeout=5,
        )

    def create_job(self, job_id: str, parameter_name: str = "w"):
        return self._stub.CreateJob(
            pb2.CreateJobRequest(
                job_id=job_id,
                parameter_name=parameter_name,
            ),
            timeout=5,
        )

    def start_training(self, job_id: str):
        return self._stub.StartTraining(
            pb2.StartTrainingRequest(job_id=job_id),
            timeout=5,
        )

    def get_training_status(self, job_id: str):
        return self._stub.GetTrainingStatus(
            pb2.GetTrainingStatusRequest(job_id=job_id),
            timeout=5,
        )


def run_cli(
    client: ManagementClient,
    input_fn: Callable[[str], str] | None = None,
    output_fn: Callable[[str], None] = print,
) -> None:
    if input_fn is None:
        input_fn = input

    output_fn("Register participants. Enter a blank ID when finished.")
    while True:
        participant_id = input_fn("Participant ID: ").strip()
        if not participant_id:
            break
        try:
            response = client.register_participant(participant_id)
        except grpc.RpcError as error:
            output_fn(
                f"Could not register participant: "
                f"{error.code().name}: {error.details()}"
            )
            continue
        output_fn(f"Participant {response.participant_id} registered.")

    while True:
        action = input_fn(
            "Choose an action: create, start, status, or quit: "
        ).strip().lower()

        if action == "create":
            job_id = input_fn("Training job ID: ").strip()
            parameter_name = (
                input_fn("Parameter name (blank for w): ").strip() or "w"
            )
            try:
                job = client.create_job(job_id, parameter_name)
            except grpc.RpcError as error:
                output_fn(
                    f"Could not create job: {error.code().name}: {error.details()}"
                )
                continue
            output_fn(
                f"Job {job.job_id} created with status "
                f"{_STATUS_NAMES[job.status]}."
            )
        elif action == "start":
            job_id = input_fn("Training job ID to start: ").strip()
            try:
                job = client.start_training(job_id)
            except grpc.RpcError as error:
                output_fn(
                    f"Could not start job: {error.code().name}: {error.details()}"
                )
                continue
            output_fn(
                f"Job {job.job_id} started with status "
                f"{_STATUS_NAMES[job.status]}."
            )
        elif action == "status":
            job_id = input_fn("Training job ID: ").strip()
            try:
                job = client.get_training_status(job_id)
            except grpc.RpcError as error:
                output_fn(
                    f"Could not retrieve job status: "
                    f"{error.code().name}: {error.details()}"
                )
                continue
            output_fn(
                f"Job {job.job_id} status: {_STATUS_NAMES[job.status]}."
            )
            if job.HasField("global_parameter"):
                output_fn(f"Global parameter: {job.global_parameter}")
        elif action == "quit":
            return
        else:
            output_fn("Unknown action. Choose create, start, status, or quit.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Manage numerical training jobs through the Coordinator."
    )
    parser.add_argument(
        "--coordinator",
        default="127.0.0.1:50051",
        help="Coordinator gRPC address (default: 127.0.0.1:50051)",
    )
    args = parser.parse_args()

    with grpc.insecure_channel(args.coordinator) as channel:
        try:
            grpc.channel_ready_future(channel).result(timeout=5)
        except grpc.FutureTimeoutError:
            print(
                f"Could not connect to Coordinator at {args.coordinator}.",
                file=sys.stderr,
            )
            return 1

        try:
            run_cli(
                ManagementClient(
                    pb2_grpc.CoordinatorServiceStub(channel)
                )
            )
        except KeyboardInterrupt:
            print("\nManagement Client stopped.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
