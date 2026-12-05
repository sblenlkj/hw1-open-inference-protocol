from fastapi.testclient import TestClient


def test_server_live(client: TestClient) -> None:
    response = client.get("/v2/health/live")

    assert response.status_code == 200
    assert response.json() == {"live": True}


def test_server_ready(client: TestClient) -> None:
    response = client.get("/v2/health/ready")

    assert response.status_code == 200
    assert response.json() == {"live": True}


def test_model_ready(client: TestClient) -> None:
    response = client.get("/v2/models/titanic/ready")

    assert response.status_code == 200
    assert response.json() == {
        "name": "titanic",
        "ready": True,
    }


def test_unknown_model_is_not_ready(client: TestClient) -> None:
    response = client.get("/v2/models/unknown/ready")

    assert response.status_code == 404


def test_versioned_model_ready(client: TestClient) -> None:
    response = client.get("/v2/models/titanic/versions/1/ready")
    assert response.status_code == 200
    assert response.json() == {"name": "titanic", "ready": True}


def test_unknown_readiness_version(client: TestClient) -> None:
    response = client.get("/v2/models/titanic/versions/2/ready")
    assert response.status_code == 404
    assert response.json() == {"error": "Model version not found"}


def test_unloaded_model_is_not_ready(client: TestClient) -> None:
    client.app.state.model_runtime.unload()
    response = client.get("/v2/health/ready")
    assert response.status_code == 503
    assert response.json() == {"live": False}
    response = client.get("/v2/models/titanic/ready")
    assert response.status_code == 503
    assert response.json() == {"name": "titanic", "ready": False}
    assert client.get("/v2/health/live").status_code == 200
