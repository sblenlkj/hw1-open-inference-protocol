import pytest

from inference_server.core.settings import Settings


def test_settings_use_defaults_when_environment_variables_are_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SERVER_VERSION", raising=False)
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("MODEL_PATH", raising=False)

    settings = Settings.from_env()

    assert settings.server_version == "0.1.0"
    assert settings.model_name == "titanic"
    assert settings.model_path == "models/titanic.onnx"


def test_settings_read_server_and_model_configuration_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SERVER_VERSION", "0.1.1")
    monkeypatch.setenv("MODEL_NAME", "test-model")
    monkeypatch.setenv("MODEL_PATH", "/models/test-model.onnx")

    settings = Settings.from_env()

    assert settings.server_version == "0.1.1"
    assert settings.model_name == "test-model"
    assert settings.model_path == "/models/test-model.onnx"
