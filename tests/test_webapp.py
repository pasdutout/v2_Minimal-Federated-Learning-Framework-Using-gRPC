from src.webapp import app


def test_web_interface_page():
    with app.test_client() as client:
        response = client.get("/")
        assert response.status_code == 200
        assert b"Federated Learning Numerical Demonstration" in response.data


def test_web_interface_runs_numerical_training_job():
    with app.test_client() as client:
        response = client.post("/run")
        assert response.status_code == 200
        assert b"Experiment status: COMPLETED" in response.data
        assert b"sample-weighted average" in response.data
        assert b"35.0" in response.data
