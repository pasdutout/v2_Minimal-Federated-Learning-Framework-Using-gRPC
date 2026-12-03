from concurrent import futures

import grpc

from proto import federated_learning_pb2_grpc
from src.coordinator.grpc_service import CoordinatorGrpcService


def create_server(
    address: str = "127.0.0.1:50051",
) -> tuple[grpc.Server, int]:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    federated_learning_pb2_grpc.add_CoordinatorServiceServicer_to_server(
        CoordinatorGrpcService(),
        server,
    )
    bound_port = server.add_insecure_port(address)
    if bound_port == 0:
        raise OSError(f"Could not bind Coordinator gRPC server to {address}")
    return server, bound_port


def serve() -> None:
    server, _ = create_server()
    server.start()
    print("Coordinator gRPC server listening on 127.0.0.1:50051")
    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        server.stop(grace=2).wait()


if __name__ == "__main__":
    serve()
