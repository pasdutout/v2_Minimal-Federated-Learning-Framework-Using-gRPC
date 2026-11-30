from src.coordinator.coordinator import Coordinator
from src.participant.participant_service import Participant


_DEMO_PARTICIPANTS = (
    ("A", (10.0,)),
    ("B", (20.0, 30.0)),
    ("C", (40.0, 50.0, 60.0)),
)


def create_demo_coordinator() -> Coordinator:
    coordinator = Coordinator()
    for participant_id, local_data in _DEMO_PARTICIPANTS:
        coordinator.register_participant(Participant(participant_id, local_data))
    return coordinator


def run_demo() -> None:
    coordinator = Coordinator()
    registered_count = 0

    while True:
        participant_id = input("Participant ID (blank when finished): ").strip()
        if not participant_id:
            break

        try:
            raw_data = input("Participant local numeric data (comma-separated): ")
            raw_values = raw_data.split(",")
            if any(not value.strip() for value in raw_values):
                raise ValueError("Enter one or more comma-separated numbers")
            local_data = tuple(float(value.strip()) for value in raw_values)
            coordinator.register_participant(
                Participant(participant_id, local_data)
            )
        except ValueError as exc:
            print(f"Registration failed: {exc}")
            continue

        registered_count += 1
        print(f"[Coordinator] Participant {participant_id} registered")

    if registered_count == 0:
        print("At least one participant must be registered before creating a job.")
        return

    while True:
        action = input(
            "Choose an action: create, start, status, or quit: "
        ).strip().lower()

        if action == "create":
            job_id = input("Training job ID: ").strip()
            try:
                job = coordinator.create_training_job(job_id)
            except ValueError as exc:
                print(f"Could not create experiment: {exc}")
                continue
            print(
                f"[Coordinator] Experiment {job.job_id} created "
                f"with status {job.status.value}"
            )
        elif action == "start":
            job_id = input("Training job ID to start: ").strip()
            try:
                job = coordinator.start_training(job_id)
            except ValueError as exc:
                print(f"Could not start experiment: {exc}")
                continue
            for task in job.tasks:
                result = job.results[task.task_id]
                print(
                    f"[Coordinator] Task {task.task_id} sent to Participant "
                    f"{task.participant_id} for parameter {task.parameter_name}"
                )
                print(
                    f"[Participant {result.participant_id}] Local parameter: "
                    f"{result.local_parameter} "
                    f"(from {result.sample_count} samples)"
                )
            print(
                f"[Coordinator] Weighted global parameter: "
                f"{job.global_parameter}"
            )
            print(f"[Coordinator] Experiment {job.job_id} {job.status.value}")
        elif action == "status":
            job_id = input("Training job ID: ").strip()
            try:
                job = coordinator.get_training_status(job_id)
            except ValueError as exc:
                print(f"Could not retrieve experiment: {exc}")
                continue
            print(f"[Coordinator] Experiment {job.job_id} {job.status.value}")
            if job.global_parameter is not None:
                print(
                    f"[Coordinator] Weighted global parameter: "
                    f"{job.global_parameter}"
                )
        elif action == "quit":
            return
        else:
            print("Unknown action. Choose create, start, status, or quit.")
