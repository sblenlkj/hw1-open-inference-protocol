from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# from inference_server.api.grpc.server import create_grpc_server
from inference_server.api.v2 import router as v2_router
from inference_server.application.runtime.model_runtime import ModelRuntime
from inference_server.core.settings import settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_path = PROJECT_ROOT / settings.model_path

    runtime = ModelRuntime(model_path)
    runtime.load()
    app.state.model_runtime = runtime

    # gRPC experiment is disabled; see docs/grpc.md.
    # grpc_server = create_grpc_server(runtime, settings)
    # grpc_server.start()

    try:
        yield
    finally:
        # grpc_server.stop(grace=5).wait()
        runtime.unload()


app = FastAPI(
    title="Open Inference Protocol Demo",
    version=settings.server_version,
    lifespan=lifespan,
)

@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail)},
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": str(exc)})


app.include_router(v2_router)


def run() -> None:
    import uvicorn

    uvicorn.run(
        "inference_server.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )
