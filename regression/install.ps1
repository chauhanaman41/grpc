param($version,$digest,$core,$plugin,$mode)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
if ($env:RUNNER_ARCH -ne 'ARM64' -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'Arm64') {throw 'Requires Windows ARM64'}
$wheels = @(Get-ChildItem wheels -Recurse -Filter '*.whl')
if ($wheels.Count -ne 2) {throw 'Expected grpcio and grpcio-tools wheels'}
$wheels | Get-FileHash | Format-List
if ((Get-FileHash 'wheels/grpcio-*.whl').Hash -ne $core -or (Get-FileHash 'wheels/grpcio_tools-*.whl').Hash -ne $plugin) {throw 'Unexpected wheel digest'}
Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/pythonarm64/$version/pythonarm64.$version.nupkg" -OutFile python.zip
if ((Get-FileHash python.zip).Hash -ne $digest) {throw 'Unexpected CPython package'}
Expand-Archive python.zip D:\runtime
D:\runtime\tools\python.exe -m venv D:\v
$py = 'D:\v\Scripts\python.exe'
& $py -c "import sys,sysconfig; print(sys.version,sysconfig.get_platform()); assert sysconfig.get_platform()=='win-arm64'"
& $py -m pip install --only-binary=:all: 'setuptools==78.1.1' 'wheel==0.43.0' $wheels.FullName
& $py -m pip check
& $py -I smoke_arm64.py
& $py -m grpc_tools.protoc --version
& $py -m pip install Cython==3.2.8 'coverage>=7.9.0' oauth2client==4.1.0 'google-auth>=1.35.0' requests==2.31.0 rsa==4.0 absl-py==1.4.0 opentelemetry-sdk==1.21.0 googleapis-common-protos typeguard==4.4.2
& $py -c "import Cython.Coverage"
git init -q D:\g
git -C D:\g fetch -q --depth 1 https://github.com/grpc/grpc.git c560bbe5a9dfd2fcc83d5666cebfd86b1dd9bdab
git -C D:\g -c core.autocrlf=false checkout -q --detach FETCH_HEAD
Set-Location D:\g
if ($mode -eq 'corrected') {
  git -c core.autocrlf=false apply "$PSScriptRoot\manifest.patch"
  git diff --stat
}
# Match tools/run_tests/helper_scripts/build_python.sh on Windows. Keep the
# locally built wheels installed while preparing pure-Python helper packages.
foreach ($pkg in 'channelz','health_checking','reflection','status','xds','csds','admin','testing','tests') {
  $dir=if ($pkg -eq 'xds') {'py_xds_protos'} else {"src/python/grpcio_$pkg"}
  if ($pkg -in 'channelz','health_checking','reflection','status','tests') {
    & $py "$dir/setup.py" preprocess
    & $py "$dir/setup.py" build_package_protos
  }
  & $py -m pip install --no-index --no-deps --no-build-isolation (Resolve-Path $dir).Path
}
& $py -m pip list
Set-Location $env:GITHUB_WORKSPACE
& $py -I regression/identity.py $core $plugin
Set-Location D:\g
& $py test/distrib/python/distribtest.py
