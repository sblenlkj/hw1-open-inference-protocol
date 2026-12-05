from fastapi.testclient import TestClient


VALID_PAYLOAD = {
    "id": "test-1",
    "inputs": [
        {
            "name": "input",
            "shape": [2, 6],
            "datatype": "FP32",
            "data": [
                [1, 29, 0, 0, 100, 0],
                [3, 30, 0, 0, 8, 1],
            ],
        }
    ],
}


def test_infer_batch(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json=VALID_PAYLOAD,
    )

    assert response.status_code == 200

    body = response.json()
    assert body["model_name"] == "titanic"
    assert body["model_version"] == "1"
    assert body["id"] == "test-1"

    label, probabilities = body["outputs"]

    assert label == {
        "name": "label",
        "shape": [2],
        "datatype": "INT64",
        "data": [1, 0],
    }

    assert probabilities["name"] == "probabilities"
    assert probabilities["shape"] == [2, 2]
    assert probabilities["datatype"] == "FP32"
    assert len(probabilities["data"]) == 4


def test_infer_rejects_wrong_data_size(client: TestClient) -> None:
    payload = {
        "inputs": [
            {
                "name": "input",
                "shape": [2, 6],
                "datatype": "FP32",
                "data": [1, 2, 3],
            }
        ]
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json=payload,
    )

    assert response.status_code == 400
    assert "requires 12" in response.json()["error"]


def test_infer_rejects_unsupported_datatype(client: TestClient) -> None:
    payload = {
        "inputs": [
            {
                "name": "input",
                "shape": [1, 6],
                "datatype": "BYTES",
                "data": ["a", "b", "c", "d", "e", "f"],
            }
        ]
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json=payload,
    )

    assert response.status_code == 400
    assert "expects datatype FP32" in response.json()["error"]


def test_infer_rejects_unknown_input_name(client: TestClient) -> None:
    payload = {
        "inputs": [
            {
                "name": "wrong",
                "shape": [1, 6],
                "datatype": "FP32",
                "data": [1, 29, 0, 0, 100, 0],
            }
        ]
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json=payload,
    )

    assert response.status_code == 400
    assert "Expected inputs" in response.json()["error"]


def test_infer_rejects_wrong_feature_dimension(client: TestClient) -> None:
    payload = {
        "inputs": [
            {
                "name": "input",
                "shape": [1, 5],
                "datatype": "FP32",
                "data": [1, 29, 0, 0, 100],
            }
        ]
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json=payload,
    )

    assert response.status_code == 400
    assert "Dimension 1 must be 6" in response.json()["error"]


def test_infer_rejects_wrong_input_datatype(client: TestClient) -> None:
    payload = {
        "inputs": [
            {
                "name": "input",
                "shape": [1, 6],
                "datatype": "INT64",
                "data": [1, 29, 0, 0, 100, 0],
            }
        ]
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json=payload,
    )

    assert response.status_code == 400
    assert "expects datatype FP32" in response.json()["error"]


def test_infer_rejects_empty_inputs(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={"inputs": []},
    )

    assert response.status_code == 400
    assert "Expected inputs" in response.json()["error"]


def test_infer_rejects_duplicate_input_names(client: TestClient) -> None:
    tensor = {
        "name": "input",
        "shape": [1, 6],
        "datatype": "FP32",
        "data": [1, 29, 0, 0, 100, 0],
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json={"inputs": [tensor, tensor]},
    )

    assert response.status_code == 400
    assert response.json()["error"] == "Duplicate input names are not allowed"


def test_infer_rejects_negative_shape_dimension(client: TestClient) -> None:
    payload = {
        "inputs": [
            {
                "name": "input",
                "shape": [-1, 6],
                "datatype": "FP32",
                "data": [1, 29, 0, 0, 100, 0],
            }
        ]
    }

    response = client.post(
        "/v2/models/titanic/infer",
        json=payload,
    )

    assert response.status_code == 400
    assert isinstance(response.json()["error"], str)


def test_infer_rejects_missing_inputs_field(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={"id": "missing-inputs"},
    )

    assert response.status_code == 400
    assert isinstance(response.json()["error"], str)


def test_infer_rejects_malformed_json(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        content='{"inputs": [',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 400
    assert isinstance(response.json()["error"], str)


def test_infer_unknown_model(client: TestClient) -> None:
    response = client.post(
        "/v2/models/unknown/infer",
        json=VALID_PAYLOAD,
    )

    assert response.status_code == 404


def test_versioned_inference(client: TestClient) -> None:
    response = client.post("/v2/models/titanic/versions/1/infer", json=VALID_PAYLOAD)
    assert response.status_code == 200
    assert response.json()["model_version"] == "1"


def test_unknown_version(client: TestClient) -> None:
    response = client.post("/v2/models/titanic/versions/2/infer", json=VALID_PAYLOAD)
    assert response.status_code == 404
    assert response.json() == {"error": "Model version not found"}


def test_requested_output(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={**VALID_PAYLOAD, "outputs": [{"name": "probabilities"}]},
    )
    assert response.status_code == 200
    assert [t["name"] for t in response.json()["outputs"]] == ["probabilities"]


def test_unknown_output(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={**VALID_PAYLOAD, "outputs": [{"name": "unknown"}]},
    )
    assert response.status_code == 400
    assert "error" in response.json()


def test_unsupported_parameters(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={**VALID_PAYLOAD, "parameters": {"custom": True}},
    )
    assert response.status_code == 400
    assert "error" in response.json()


def test_flattened_batch(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={"inputs": [{"name": "input", "datatype": "FP32",
                         "shape": [2, 6], "data": [1, 29, 0, 0, 100, 0, 3, 30, 0, 0, 8, 1]}]},
    )
    assert response.status_code == 200
    assert response.json()["outputs"][0]["data"] == [1, 0]
    assert "id" not in response.json()


def test_empty_batch(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={"inputs": [{"name": "input", "datatype": "FP32", "shape": [0, 6], "data": []}]},
    )
    assert response.status_code == 400
    assert "error" in response.json()


def test_fp32_overflow(client: TestClient) -> None:
    response = client.post(
        "/v2/models/titanic/infer",
        json={"inputs": [{"name": "input", "datatype": "FP32", "shape": [1, 6], "data": [1e100]*6}]},
    )
    assert response.status_code == 400
    assert "error" in response.json()
