"""Run the review patch verbatim and check its build log."""
from pathlib import Path
import hashlib, os, re, subprocess, sys

root = Path("D:/g")
out = Path("out").resolve()
helper = root / "tools/run_tests/artifacts/build_artifact_python_windows_arm64.py"
patch = Path(__file__).with_name("arm64.patch").resolve()
assert os.environ["VSCMD_ARG_TGT_ARCH"].lower() == "arm64"
# The tracked Bazel BUILD file also matches 'build' on Windows.
for directory in ("pyb", "dist", "build"):
    assert not (root / directory).is_dir(), directory
assert not out.exists()
subprocess.run(["git", "-c", "core.autocrlf=false", "apply", str(patch)], cwd=root, check=True)
digest = hashlib.sha256(helper.read_bytes()).hexdigest()
print("Helper SHA256:", digest, sys.version, flush=True)
assert digest == "1913fe5e2390dca84daba73d5a8bd70d412b40ef77f74c4501426db0ca307753"
subprocess.run([sys.executable, str(helper.with_name(helper.stem + "_test.py"))], cwd=root, check=True)
env = dict(os.environ, ARTIFACTS_OUT=str(out), PYTHONPATH=str(patch.parent),
           GRPC_RELEASE_BUILD="1", _CL_="/bigobj")
for name in ("CL","LINK","_LINK_","GRPC_PYTHON_CFLAGS","GRPC_PYTHON_LDFLAGS","GRPC_PYTHON_BUILD_USE_SHORT_TEMP_DIR_NAME"):
    assert not env.get(name), name
cmd = [sys.executable, str(helper), "D:/pythonarm64/tools"]
print(cmd, flush=True)
compiles = links = 0
with Path("build.log").open("w", encoding="utf8") as log:
    process = subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace")
    for line in process.stdout:
        log.write(line)
        if re.search(r'cl\.exe"? /c ', line, re.I):
            compiles += 1
            assert {"/O2", "/GL", "/DNDEBUG"} <= set(line.split())
            assert not {"/Od", "/GL-"}.intersection(line.split())
            if compiles % 100 == 1:
                print("Compiled", compiles, flush=True)
        if "link.exe" in line.lower() and "/LTCG" in line:
            links += 1
        if "error " in line.lower() or "Error:" in line:
            print(line[:350], flush=True)
    status = process.wait()
if status:
    print(Path("build.log").read_text(encoding="utf8")[-2400:])
    sys.exit(status)
assert compiles == 1485 and links, (compiles, links)
wheel, = out.glob("grpcio-*.whl")
print(compiles, "sources /O2 /GL /DNDEBUG /LTCG", wheel.name, hashlib.sha256(wheel.read_bytes()).hexdigest())
