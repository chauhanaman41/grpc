"""Exercise the installed grpcio wheel on native Windows ARM64 CPython."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sysconfig
import sys

abi = f"{sys.version_info.major}{sys.version_info.minor}"
print(sys.version, sysconfig.get_platform(), flush=True)
if sysconfig.get_platform() != "win-arm64" or abi not in ("312","313"):
    raise SystemExit("Use native Windows ARM64 CPython 3.12 or 3.13.")

import grpc
from grpc._cython import cygrpc

if not Path(cygrpc.__file__).name.endswith(f".cp{abi}-win_arm64.pyd"):
    raise SystemExit(f"Unexpected extension: {cygrpc.__file__}")
if grpc.__version__ != "1.87.0.dev0":
    raise SystemExit(f"Unexpected grpcio version: {grpc.__version__}")
with ThreadPoolExecutor(max_workers=1) as executor:
    server = grpc.server(executor)
    echo = grpc.unary_unary_rpc_method_handler(lambda request, context: request)
    server.add_generic_rpc_handlers((
        grpc.method_handlers_generic_handler("test.Echo", {"Ping": echo}),
    ))
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            result = channel.unary_unary("/test.Echo/Ping")(b"coffee", timeout=10)
            if result != b"coffee":
                raise RuntimeError(f"Unexpected response: {result!r}")
            try:
                channel.unary_unary("/test.Echo/Missing")(b"", timeout=10)
            except grpc.RpcError as error:
                if error.code() != grpc.StatusCode.UNIMPLEMENTED:
                    raise
            else:
                raise RuntimeError("Missing method unexpectedly succeeded")
    finally:
        server.stop(0).wait(5)
print("Native ARM64 import and unary RPC passed", cygrpc.__file__)
