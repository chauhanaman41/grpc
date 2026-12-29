"""Verify installed code against the artifacts before running regressions."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import struct
import sys
import zipfile

import grpc
from grpc._cython import cygrpc


def machine(data):
    offset = struct.unpack_from("<I", data, 60)[0]
    assert data[offset:offset+6] == b"PE\0\0\x64\xaa"


machine(Path(sys.executable).read_bytes())
machine(Path(sys._base_executable).read_bytes())
print(sys.executable, platform.machine(), sys.version, grpc.__file__, cygrpc.__file__)
for name, expected in zip(("grpcio", "grpcio_tools"), sys.argv[1:], strict=True):
    dist = importlib.metadata.distribution(name)
    digest = json.loads(dist.read_text("direct_url.json"))["archive_info"]["hashes"]["sha256"]
    wheel, = Path("wheels").glob(name + "-*.whl")
    assert digest == expected == hashlib.sha256(wheel.read_bytes()).hexdigest()
    with zipfile.ZipFile(wheel) as archive:
        for member in archive.namelist():
            if member.endswith((".py", ".pyd")):
                installed = Path(dist.locate_file(member)).resolve()
                assert installed.is_relative_to(sys.prefix)
                data = installed.read_bytes()
                assert archive.read(member) == data
                if member.endswith(".pyd"):
                    machine(data)
                if member.startswith("grpc/_cython/cygrpc.") and member.endswith(".pyd"):
                    assert installed == Path(cygrpc.__file__).resolve()
                if member == "grpc/__init__.py":
                    assert installed == Path(grpc.__file__).resolve()
    print("Verified", name, digest)
