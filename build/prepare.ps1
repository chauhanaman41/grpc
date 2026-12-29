param($version,$package)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$rev='c560bbe5a9dfd2fcc83d5666cebfd86b1dd9bdab'
git init -q D:\g
git -C D:\g fetch -q --depth 1 https://github.com/grpc/grpc.git $rev
git -C D:\g checkout -q --detach FETCH_HEAD
git -C D:\g submodule update --init --depth 1 --jobs 4 third_party/abseil-cpp third_party/boringssl-with-bazel third_party/cares/cares third_party/protobuf third_party/re2 third_party/zlib
foreach ($name in 'python','pythonarm64') {
  Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/$name/$version/$name.$version.nupkg" -OutFile "$name.zip"
  Expand-Archive "$name.zip" "D:\$name"
}
D:\python\tools\python.exe -m venv D:\v
D:\v\Scripts\python.exe -m pip install --no-cache-dir build setuptools==78.1.1 wheel==0.43.0 Cython==3.2.8 packaging pefile
if ($package -eq 'grpcio_tools') {
  Set-Location D:\g
  D:\v\Scripts\python.exe tools/distrib/python/make_grpcio_tools.py
}
