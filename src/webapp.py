from flask import Flask, render_template

from src.management.client import create_demo_coordinator


app = Flask(__name__)


def create_app() -> Flask:
    return app


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/run")
def run():
    coordinator = create_demo_coordinator()
    timeline = [
        "Coordinator started",
        "Participant A registered",
        "Participant B registered",
        "Participant C registered",
    ]

    try:
        job = coordinator.create_training_job("JOB_001")
        timeline.append("Experiment JOB_001 created")
        job = coordinator.start_training(job.job_id)
        task_rows = []
        for task in job.tasks:
            result = job.results[task.task_id]
            timeline.append(
                f"Coordinator sent {task.parameter_name} task {task.task_id} "
                f"to Participant {task.participant_id}"
            )
            timeline.append(
                f"Participant {result.participant_id} returned local parameter "
                f"{result.local_parameter} from {result.sample_count} samples"
            )
            timeline.append(f"Coordinator collected result for {task.task_id}")
            task_rows.append(
                {
                    "task_id": task.task_id,
                    "participant_id": task.participant_id,
                    "parameter_name": task.parameter_name,
                    "local_parameter": result.local_parameter,
                    "sample_count": result.sample_count,
                }
            )

        timeline.append("Coordinator computed a sample-weighted average")
        timeline.append(f"Global parameter: {job.global_parameter}")
        timeline.append("Experiment JOB_001 completed")
        status = coordinator.get_training_status(job.job_id)

        return render_template(
            "index.html",
            timeline=timeline,
            task_rows=task_rows,
            status=status.status.value,
            global_parameter=status.global_parameter,
        )
    except ValueError as exc:
        return render_template(
            "index.html",
            error=str(exc),
            timeline=timeline,
        )


if __name__ == "__main__":
    app.run(debug=True)
