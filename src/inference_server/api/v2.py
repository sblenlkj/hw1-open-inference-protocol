from fastapi import APIRouter, HTTPException, Response

from inference_server.api.dependencies import ModelRuntimeDep, SettingsDep
from inference_server.api.schemas import (
    InferenceRequest,
    InferenceResponse,
    LiveResponse,
    ModelMetadataResponse,
    ModelReadyResponse,
    ServerMetadataResponse,
)
from inference_server.application.mappers.inference import (
    numpy_outputs_to_response,
    inputs_to_numpy,
)
from inference_server.application.mappers.metadata import map_runtime_tensor
from inference_server.core.settings import Settings

router = APIRouter()


def _check_model(model_name: str, model_version: str | None, settings: Settings) -> None:
    if model_name != settings.model_name:
        raise HTTPException(status_code=404, detail="Model not found")
    if model_version is not None and model_version != settings.model_version:
        raise HTTPException(status_code=404, detail="Model version not found")


@router.get("/v2", response_model=ServerMetadataResponse)
def server_metadata(settings: SettingsDep) -> ServerMetadataResponse:
    return ServerMetadataResponse(
        name=settings.server_name,
        version=settings.server_version,
        extensions=[],
    )


@router.get("/v2/health/live", response_model=LiveResponse)
def server_live() -> LiveResponse:
    return LiveResponse(live=True)


@router.get("/v2/health/ready", response_model=LiveResponse)
def server_ready(runtime: ModelRuntimeDep, response: Response) -> LiveResponse:
    if not runtime.is_loaded:
        response.status_code = 503
    return LiveResponse(live=runtime.is_loaded)


@router.get(
    "/v2/models/{model_name}/versions/{model_version}/ready",
    response_model=ModelReadyResponse,
)
@router.get(
    "/v2/models/{model_name}/ready",
    response_model=ModelReadyResponse,
)
def model_ready(
    model_name: str,
    runtime: ModelRuntimeDep,
    settings: SettingsDep,
    response: Response,
    model_version: str | None = None,
) -> ModelReadyResponse:
    _check_model(model_name, model_version, settings)
    if not runtime.is_loaded:
        response.status_code = 503

    return ModelReadyResponse(
        name=settings.model_name,
        ready=runtime.is_loaded,
    )


@router.post(
    "/v2/models/{model_name}/versions/{model_version}/infer",
    response_model=InferenceResponse,
    response_model_exclude_none=True,
)
@router.post(
    "/v2/models/{model_name}/infer",
    response_model=InferenceResponse,
    response_model_exclude_none=True,
)
def infer(
    model_name: str,
    payload: InferenceRequest,
    runtime: ModelRuntimeDep,
    settings: SettingsDep,
    model_version: str | None = None,
) -> InferenceResponse:
    _check_model(model_name, model_version, settings)
    if not runtime.is_loaded:
        raise HTTPException(status_code=503, detail="Model is not ready")

    try:
        if payload.parameters or any(t.parameters for t in payload.inputs) or any(
            t.parameters for t in payload.outputs or []
        ):
            raise ValueError("Parameters are not supported")

        requested = [t.name for t in payload.outputs or []]
        available = {t.name for t in runtime.session.get_outputs()}
        if len(requested) != len(set(requested)):
            raise ValueError("Duplicate output names are not allowed")
        if not set(requested).issubset(available):
            raise ValueError("Unknown requested output")

        if any(0 in t.shape for t in payload.inputs):
            raise ValueError("Empty tensors are not supported by this service")

        feeds = inputs_to_numpy(
            payload.inputs,
            expected_inputs=list(runtime.session.get_inputs()),
        )
        output_names, outputs = runtime.infer(feeds)
        if payload.outputs is not None:
            by_name = dict(zip(output_names, outputs, strict=True))
            output_names = requested
            outputs = [by_name[name] for name in requested]
        return numpy_outputs_to_response(
            model_name=settings.model_name,
            model_version=settings.model_version,
            request_id=payload.id,
            output_names=output_names,
            outputs=outputs,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/v2/models/{model_name}/versions/{model_version}",
    response_model=ModelMetadataResponse,
)
@router.get(
    "/v2/models/{model_name}",
    response_model=ModelMetadataResponse,
)
def model_metadata(
    model_name: str,
    runtime: ModelRuntimeDep,
    settings: SettingsDep,
    model_version: str | None = None,
) -> ModelMetadataResponse:
    _check_model(model_name, model_version, settings)
    if not runtime.is_loaded:
        raise HTTPException(status_code=503, detail="Model is not ready")

    session = runtime.session

    return ModelMetadataResponse(
        name=settings.model_name,
        versions=[settings.model_version],
        platform=settings.model_platform,
        inputs=[map_runtime_tensor(item) for item in session.get_inputs()],
        outputs=[map_runtime_tensor(item) for item in session.get_outputs()],
    )
