import json,os,platform,sys,shutil,importlib
from pathlib import Path
import grpc, grpc_tools.command
print(sys.version, platform.machine(), grpc.__version__)
root = Path("src/python/grpcio_tests")
shutil.copytree("src/proto", root/"src/proto")
for d,_,_ in os.walk(root/'src'):
    (Path(d)/'__init__.py').touch()
grpc_tools.command.build_package_protos(str(root))
sys.path.insert(0,str(root.resolve()))
import tests
report={}
for suite in ("tests","tests_aio"):
    expected=json.loads((root/suite/'tests.json').read_text())
    loader=tests.Loader()
    loader.loadTestsFromNames([suite])
    actual=sorted({c.id().rsplit(".",1)[0] for c in tests._loader.iterate_suite_cases(loader.suite)})
    missing=sorted(set(expected)-set(actual))
    extra=sorted(set(actual)-set(expected))
    print(suite,len(actual),'missing',missing,'extra',extra,flush=True)
    for name in missing:
        try: importlib.import_module(name.rsplit(".",1)[0])
        except Exception as e: print(name,e)
    report[suite]=dict(actual=actual,missing=missing,extra=extra,sorted_match=expected==actual)
Path('discovery.json').write_text(json.dumps(report,indent=2))
assert all(v['sorted_match'] for v in report.values())
import unittest
from tests._sanity._sanity_test import SanityTest
from tests_aio._sanity._sanity_test import AioSanityTest
result = unittest.TextTestRunner(verbosity=2).run(
    unittest.TestSuite(cls("testTestsJsonUpToDate") for cls in (SanityTest, AioSanityTest))
)
sys.exit(not result.wasSuccessful())
