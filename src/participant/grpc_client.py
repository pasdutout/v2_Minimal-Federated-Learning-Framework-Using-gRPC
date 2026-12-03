import argparse
import math
import time

import grpc

from proto import federated_learning_pb2 as pb2
from proto import federated_learning_pb2_grpc as pb2_grpc
from src.models.training_result import TrainingResult
from src.models.training_task import TrainingTask
from src.participant.participant_service import Participant


def run_participant(
    participant: Participant,
    coordinator_address: str = "127.0.0.1:50051",
    poll_interval: float = 1.0,
) -> TrainingResult:
    if not math.isfinite(poll_interval) or poll_interval <= 0:
        raise ValueError("Poll interval must be a positive finite number")

    with grpc.insecure_channel(coordinator_address) as channel:
        stub = pb2_grpc.CoordinatorServiceStub(channel)
        waiting_message_printed = False

        while True:
            try:
                response = stub.GetTrainingTask(
                    pb2.GetTrainingTaskRequest(
                        participant_id=participant.participant_id
                    ),
                    timeout=5,
                )
            except grpc.RpcError as error:
                if error.code() not in (
                    grpc.StatusCode.NOT_FOUND,
                    grpc.StatusCode.UNAVAILABLE,
                ):
                    raise
                if not waiting_message_printed:
                    print(
                        f"Participant {participant.participant_id} is waiting "
                        "for Coordinator registration or availability.",
                        flush=True,
                    )
                    waiting_message_printed = True
                time.sleep(poll_interval)
                continue

            waiting_message_printed = False
            assignment = response.WhichOneof("assignment")
            if assignment == "no_task":
                time.sleep(poll_interval)
                continue
            if assignment != "task":
                raise RuntimeError(
                    "Coordinator returned a task response without an assignment"
                )

            remote_task = response.task
            task = TrainingTask(
                task_id=remote_task.task_id,
                job_id=remote_task.job_id,
                participant_id=remote_task.participant_id,
                parameter_name=remote_task.parameter_name,
            )
            result = participant.execute_task(task)
            if not math.isfinite(result.local_parameter):
                raise ValueError("Local parameter must be finite")

            stub.SubmitTrainingResult(
                pb2.SubmitTrainingResultRequest(
                    participant_id=result.participant_id,
                    task_id=result.task_id,
                    local_parameter=result.local_parameter,
                    sample_count=result.sample_count,
                ),
                timeout=5,
            )
            return result


def _parse_local_data(raw_data: str) -> tuple[float, ...]:
    raw_values = raw_data.split(",")
    if any(not value.strip() for value in raw_values):
        raise ValueError("Enter one or more comma-separated numbers")
    try:
        return tuple(float(value.strip()) for value in raw_values)
    except ValueError as error:
        raise ValueError("Local data must contain comma-separated numbers") from error


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a numerical Participant that pulls a task over gRPC."
    )
    parser.add_argument("--participant-id", required=True)
    parser.add_argument(
        "--data",
        required=True,
        help="Participant-local numeric samples, comma-separated",
    )
    parser.add_argument(
        "--coordinator",
        default="127.0.0.1:50051",
        help="Coordinator gRPC address (default: 127.0.0.1:50051)",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=1.0,
        help="Seconds to wait between task requests (default: 1)",
    )
    args = parser.parse_args()

    try:
        local_data = _parse_local_data(args.data)
        participant = Participant(args.participant_id, local_data)
        result = run_participant(
            participant,
            coordinator_address=args.coordinator,
            poll_interval=args.poll_interval,
        )
    except ValueError as error:
        parser.error(str(error))

    print(
        f"Participant {result.participant_id} submitted task {result.task_id}: "
        f"local parameter {result.local_parameter} from "
        f"{result.sample_count} samples.",
        flush=True,
    )


if __name__ == "__main__":
    main()
