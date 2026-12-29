"""Run the manifests in tools/run_tests/run_tests.py using gRPC's own runner."""
import collections
import json
import logging
import os
from pathlib import Path
import subprocess
import sys

CHECKOUT = Path(os.environ.get("TEST_CHECKOUT", "D:/g")).resolve()
ROOT = CHECKOUT / "src/python/grpcio_tests"
REPORT = Path(os.environ.get("TEST_REPORT", Path(__file__).resolve().parents[1] / "results"))


def child(name):
    sys.path.insert(0, str(ROOT))
    import tests
    loader = tests.Loader()
    suite = name.split(".")[0]
    if name == suite:
        logger = tests._loader.logger
        logger.setLevel(logging.DEBUG)
        logger.addHandler(logging.FileHandler(REPORT / f"{suite}-loader.log"))
    loader.loadTestsFromNames([suite])
    if name == suite:
        ids = sorted(case.id() for case in tests._loader.iterate_suite_cases(loader.suite))
        (REPORT / f"{suite}-ids.json").write_text(json.dumps(ids, indent=2))
        classes = sorted({case.rsplit(".", 1)[0] for case in ids})
        (REPORT / f"{suite}-discovered.json").write_text(json.dumps(classes, indent=2))
        return
    selected = [case.id() for case in tests._loader.iterate_suite_cases(loader.suite)
                if case.id().rsplit(".", 1)[0] == name]
    print(name, len(selected), "tests", flush=True)
    os.environ["GRPC_PYTHON_TESTRUNNER_FILTER"] = name + "."
    result = tests.Runner(dedicated_threads=suite == "tests").run(loader.suite)
    cases = [{"name": case.name, "outcome": case.kind, "reason": str(case.skip_reason or "")}
             for case in result.cases.values()]
    (REPORT / f"{name}.json").write_text(json.dumps(cases, indent=2))
    if not result.wasSuccessful() or not cases or len(cases) != len(selected):
        raise SystemExit(1)


def run(name):
    env = dict(os.environ)
    if name.startswith("tests_aio."):
        env["GRPC_ENABLE_FORK_SUPPORT"] = "0"
    log = REPORT / f"{name}.txt"
    with log.open("wb") as output:
        try:
            rc = subprocess.run([sys.executable, str(Path(__file__).resolve()), name],
                                env=env, cwd=CHECKOUT, stdout=output,
                                stderr=subprocess.STDOUT, timeout=600).returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
    results = REPORT / f"{name}.json"
    cases = json.loads(results.read_text()) if results.exists() else []
    failed = bool(rc or not cases)
    counts = collections.Counter(t["outcome"] for t in cases)
    print(name, rc, dict(counts), flush=True)
    if failed:
        print(log.read_text(errors="replace")[-2400:], flush=True)
    return dict(name=name, status=rc, failed=failed, counts=dict(counts))


def main():
    REPORT.mkdir(exist_ok=True)
    manifest = []
    discovered = []
    for suite in ("tests", "tests_aio"):
        manifest.extend(json.loads((ROOT / suite / "tests.json").read_text()))
        subprocess.run([sys.executable, str(Path(__file__).resolve()), suite],
                       cwd=CHECKOUT, check=True, timeout=180)
        discovered.extend(json.loads((REPORT / f"{suite}-discovered.json").read_text()))
    # Both upstream SanityTest classes exclude observability on Windows.
    unsupported = [n for n in manifest if ".observability." in n]
    supported = [n for n in manifest if n not in unsupported]
    corrected = os.environ["MANIFEST_MODE"] == "corrected"
    assert len(supported) == len(set(supported)) == (160 if corrected else 155)
    assert len(unsupported) == 10
    extra = sorted(set(discovered) - set(manifest))
    missing = sorted(set(supported) - set(discovered))
    print("Additional classes", extra, "Missing classes", missing, flush=True)
    supported.extend(extra)
    assert len(supported) == len(set(discovered)) == 160
    # The upstream runner writes report.xml relative to the source checkout.
    rows = [run(name) for name in supported]
    failed = [r["name"] for r in rows if r["failed"]]
    totals = collections.Counter()
    for r in rows:
        totals.update(r["counts"])
    summary = dict(classes=len(rows), outcomes=dict(totals), failed=failed,
                   unsupported=unsupported, additional=extra, missing=missing)
    (REPORT / "summary.json").write_text(json.dumps(dict(summary, runs=rows), indent=2))
    print("RESULT", json.dumps(summary), flush=True)
    if failed or missing or (corrected and extra) or set(totals) - {"success", "skip", "expected failure"}:
        raise SystemExit(1)


if __name__ == "__main__":
    child(sys.argv[1]) if len(sys.argv) > 1 else main()
