# gRPC experiment

The Homework 1 inference service was implemented with both REST and gRPC using the KServe Open Inference Protocol. The gRPC implementation is retained as a learning experiment, but its startup and shutdown are disabled in `src/inference_server/main.py`. REST on port 8000 is the active application transport for subsequent homework. The independent gRPC tests and dependencies are retained in the opt-in `grpc` dependency group; they are not installed by default.

## Contract and code generation

The original [KServe protobuf contract](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_grpc.proto) is stored at:

```text
proto/inference_server/grpc_generated/open_inference_grpc.proto
```

It defines messages and the `inference.GRPCInferenceService` service with six unary RPCs: ServerLive, ServerReady, ModelReady, ServerMetadata, ModelMetadata and ModelInfer.

Generate Python code with:

```bash
uv run --group grpc python scripts/generate_grpc.py
```

The script invokes the equivalent of:

```bash
python -m grpc_tools.protoc \
  -I proto \
  --python_out=src \
  --pyi_out=src \
  --grpc_python_out=src \
  proto/inference_server/grpc_generated/open_inference_grpc.proto
```

The path relative to the proto include root determines the generated Python module path. The output is stored in `src/inference_server/grpc_generated/`.

| Generated file | Responsibility |
| --- | --- |
| `open_inference_grpc_pb2.py` | Serialized schema descriptors and dynamically constructed message classes. The protobuf runtime provides serialization and deserialization. |
| `open_inference_grpc_pb2.pyi` | Static type declarations for IDEs and type checkers; not executed at runtime. |
| `open_inference_grpc_pb2_grpc.py` | Client Stub, base server Servicer, and RPC handler registration function. |

`grpcio-tools` is needed for generation; `grpcio` and `protobuf` are needed to execute the generated code. Do not edit generated files manually.

## Client: Stub and Channel

The smoke client in `scripts/grpc_smoke_client.py` constructs a protobuf request and invokes a generated Stub:

```python
with grpc.insecure_channel("localhost:8081") as channel:
    stub = pb2_grpc.GRPCInferenceServiceStub(channel)
    response = stub.ModelInfer(request, timeout=5)
```

The generated Stub configures each RPC as a callable. For ModelInfer, the relevant code is equivalent to:

```python
self.ModelInfer = channel.unary_unary(
    "/inference.GRPCInferenceService/ModelInfer",
    request_serializer=pb2.ModelInferRequest.SerializeToString,
    response_deserializer=pb2.ModelInferResponse.FromString,
    _registered_method=True,
)
```

The Channel manages communication with the remote endpoint. Calling the Stub serializes the request, sends a gRPC call over HTTP/2, and deserializes the response. The timeout bounds the client's wait for the RPC. The Stub is a client-side proxy, not the actual inference implementation.

## Server: Servicer and registration

`api/grpc/service.py` implements `InferenceGrpcService`, inheriting from the generated `GRPCInferenceServiceServicer`. The base class contains unimplemented methods; our subclass supplies the actual behavior.

`api/grpc/server.py` creates a synchronous gRPC server with a thread pool and registers our implementation:

```python
server = grpc.server(ThreadPoolExecutor())
pb2_grpc.add_GRPCInferenceServiceServicer_to_server(
    InferenceGrpcService(runtime, settings),
    server,
)
server.add_insecure_port(f"{settings.grpc_host}:{settings.grpc_port}")
```

The generated registration function constructs a mapping from RPC names to handlers. For ModelInfer (simplified aliases):

```python
rpc_method_handlers = {
    "ModelInfer": grpc.unary_unary_rpc_method_handler(
        servicer.ModelInfer,
        request_deserializer=pb2.ModelInferRequest.FromString,
        response_serializer=pb2.ModelInferResponse.SerializeToString,
    ),
}
```

It registers these handlers under the service name `inference.GRPCInferenceService`. This is the explicit connection between the network RPC path and our bound Python method. Inheritance alone does not expose a method over the network.

Adding an RPC to the contract, regenerating the files, and implementing the method in the subclass is sufficient for the existing registration function to register it.

## Inference request flow

```text
Client protobuf request
    -> Stub / Channel (serialize, HTTP/2)
    -> gRPC runtime (route, deserialize)
    -> InferenceGrpcService.ModelInfer(request, context)
    -> request_input_to_port()
    -> shared inputs_to_numpy()
    -> ModelRuntime.infer() / ONNX Runtime
    -> numpy_output_to_proto()
    -> protobuf response
    -> gRPC runtime (serialize, HTTP/2)
    -> client Stub (deserialize)
```

The synchronous server dispatches handlers through its thread pool. The `context` argument is provided by gRPC and allows the handler to report RPC errors, for example `context.abort(grpc.StatusCode.INVALID_ARGUMENT, ...)`.

The transport-specific mappers in `api/grpc/mappers.py` convert protobuf tensors into the shared input interface and NumPy outputs back into protobuf tensors. REST and gRPC reuse the same model runtime and input validation. The experiment supports typed tensor contents; raw input contents, inference parameters and requested output filtering are not implemented.

## Lifecycle and running the experiment

Originally, FastAPI lifespan loaded the ONNX model, created and started the gRPC server on port 8081 using the same runtime, and stopped gRPC before unloading the model. gRPC is a separate listener, not a FastAPI route.

To temporarily re-enable the experiment locally, uncomment the gRPC import, creation, start and stop lines in `main.py`, then run:

```bash
uv run --group grpc inference-server
# In another terminal:
uv run --group grpc python scripts/grpc_smoke_client.py
```

The gRPC endpoint uses an insecure channel for local experimentation, without TLS. The Dockerfile now exposes only the active REST port; if testing gRPC in Docker, re-enable the server, export requirements with `--group grpc`, rebuild the image and explicitly publish port 8081 as well.

The gRPC tests start their own server on an ephemeral port, independently of FastAPI startup:

```bash
uv run --group grpc pytest tests/grpc_api -v
```

## Takeaways

Protobuf describes and serializes messages; gRPC adds remote method invocation, generated client/server bindings and HTTP/2 transport. The generated registration function connects RPC paths to handwritten business logic. A shared application layer allows different transports to reuse inference logic without duplicating the model runtime.
