import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    server_name: str = "titanic-inference-server"
    server_version: str = "0.1.0"

    model_name: str = "titanic"
    model_version: str = "1"
    model_platform: str = "onnx_onnxv1"
    model_path: str = "models/titanic.onnx"

    grpc_host: str = "0.0.0.0"
    grpc_port: int = 8081

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        return cls(
            server_version=os.getenv("SERVER_VERSION", defaults.server_version),
            model_name=os.getenv("MODEL_NAME", defaults.model_name),
            model_path=os.getenv("MODEL_PATH", defaults.model_path),
        )


settings = Settings.from_env()
