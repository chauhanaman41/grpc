import os, sys, sysconfig, subprocess, zipfile, hashlib
from pathlib import Path
import pefile
from packaging.utils import parse_wheel_filename

package = sys.argv[1]
work = Path("D:/g")
if package == "grpcio_tools":
    work /= "tools/distrib/python/grpcio_tools"
assert os.environ["VSCMD_ARG_TGT_ARCH"].lower() == "arm64"
# BoringSSL checks in two Windows archive test fixtures. Only the output
# paths below are read by setuptools for incremental compilation.
for dirname in ("o", "b", "pyb", "dist"):
    assert not (work / dirname).exists(), dirname
abi = "cp%d%d" % sys.version_info[:2]
target = Path("D:/pythonarm64/tools")
assert (target / ("libs/python" + abi[2:] + ".lib")).is_file()
config = Path("D:/target.cfg")
config.write_text(f"""[build]
plat_name=win-arm64
build_base=b
[build_ext]
inplace=0
build_temp=o
include_dirs={target / 'include'}
library_dirs={target / 'libs'}
[bdist_wheel]
plat_name=win_arm64
""")
env = dict(os.environ, DISTUTILS_USE_SDK="1", DIST_EXTRA_CONFIG=str(config),
           GRPC_PYTHON_BUILD_WITH_CYTHON="1", GRPC_PYTHON_OVERRIDE_EXT_SUFFIX=f".{abi}-win_arm64.pyd",
           PYTHONPATH=str(Path(__file__).parent.resolve()), GRPC_RELEASE_BUILD="1", _CL_="/bigobj")
out = Path("out").resolve()
log = Path("build.log")
with log.open("w", encoding="utf8") as f:
    process = subprocess.Popen([sys.executable, "-m", "build", "--no-isolation", "--wheel", "--outdir", str(out)],
                               cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    count = 0
    for line in process.stdout:
        f.write(line)
        if "cl.exe /c " in line:
            count += 1
            if count % 100 == 1:
                print("Compiling", count, line[-130:], flush=True)
        elif "error " in line.lower() or "link.exe @" in line:
            print(line[:350], flush=True)
    code = process.wait()
if code:
    print(log.read_text(encoding="utf8")[-3000:])
    sys.exit(code)
data = log.read_text(encoding="utf8")
assert all(flag in data for flag in ("/O2", "/GL", "/DNDEBUG", "/LTCG"))
wheel, = out.glob("*.whl")
tag = f"{abi}-{abi}-win_arm64"
assert {str(t) for t in parse_wheel_filename(wheel.name)[3]} == {tag}
with zipfile.ZipFile(wheel) as z:
    assert z.testzip() is None
    binary, = [n for n in z.namelist() if n.endswith(".pyd")]
    assert binary.endswith(f".{abi}-win_arm64.pyd")
    image = pefile.PE(data=z.read(binary), fast_load=True)
    assert image.FILE_HEADER.Machine == 0xaa64
    image.parse_data_directories(directories=[1])
    assert "python"+abi[2:]+".dll" in [x.dll.decode().lower() for x in image.DIRECTORY_ENTRY_IMPORT]
print(wheel, hashlib.sha256(wheel.read_bytes()).hexdigest(), count, "sources, /O2 /GL /LTCG")
