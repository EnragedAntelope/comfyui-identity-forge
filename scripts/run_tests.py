#!/usr/bin/env python
"""Run the unittest suite across every CPU core. Standard library only.

The same tests, found the same way, as ``python -m unittest discover -s tests -t .``;
most of the suite is sweeps over hundreds of seeds, which share nothing and split
cleanly. Usage (from the repo root)::

    python scripts/run_tests.py                       # everything (what CI runs)
    python scripts/run_tests.py tests.test_vault      # a module, class or test
    python scripts/run_tests.py --slowest 20          # and list the slowest tests
    python scripts/run_tests.py --jobs 1              # one worker, easier to debug

Each test runs alone in a worker, except that a class with a ``setUpClass`` stays
together so the fixture is built once. Fails if any discovered test did not run.
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import time
import unittest
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _init_worker() -> None:
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import tests  # noqa: F401  -- registers the comfy_api stub before any node import


def _tests(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _tests(item)
        else:
            yield item


def _unit(test: unittest.TestCase) -> str:
    """The name of the smallest piece ``test`` can run in."""
    cls = type(test)
    shared = cls.setUpClass.__func__ is not unittest.TestCase.setUpClass.__func__
    return f"{cls.__module__}.{cls.__qualname__}" if shared else test.id()


class _Result(unittest.TextTestResult):
    def startTest(self, test: unittest.TestCase) -> None:
        super().startTest(test)
        self._began = time.perf_counter()

    def stopTest(self, test: unittest.TestCase) -> None:
        super().stopTest(test)
        self.timings.append((time.perf_counter() - self._began, test.id()))


def _run(unit: str) -> dict:
    """Run one unit in a worker; everything returned is plain picklable data."""
    stream = io.StringIO()
    result = _Result(unittest.runner._WritelnDecorator(stream), True, 0)
    result.timings = []
    # Captured, and shown only for a failing test.
    result.buffer = True
    unittest.defaultTestLoader.loadTestsFromName(unit).run(result)
    if not result.wasSuccessful():
        result.printErrors()
        for test in result.unexpectedSuccesses:
            stream.write(f"UNEXPECTED SUCCESS: {test.id()}\n")
    return {"skipped": [test.id() for test, _ in result.skipped],
            "ok": result.wasSuccessful(), "report": stream.getvalue(),
            "timings": result.timings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="dotted test names (default: all)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--slowest", type=int, default=0, metavar="N")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    _init_worker()
    loader = unittest.TestLoader()
    suite = (loader.loadTestsFromNames(args.names) if args.names
             else loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)))
    if loader.errors:
        print("\n".join(loader.errors))
        return 1
    found = list(_tests(suite))
    units = list(dict.fromkeys(_unit(test) for test in found))
    if not found:
        print("No tests found.")
        return 1

    done, failed = [], 0
    # "spawn" on every OS: a worker starts from a clean import, as it does on Windows.
    with ProcessPoolExecutor(args.jobs, get_context("spawn"), _init_worker) as pool:
        for future in as_completed([pool.submit(_run, unit) for unit in units]):
            outcome = future.result()  # a worker that died raises here
            done.append(outcome)
            if not outcome["ok"]:
                failed += 1
                print(outcome["report"], flush=True)

    timings = sorted((t for o in done for t in o["timings"]), reverse=True)
    for seconds, name in timings[:args.slowest]:
        print(f"{seconds:8.2f}s  {name}")
    skipped = {name for o in done for name in o["skipped"]}
    missing = {test.id() for test in found} - {name for _, name in timings} - skipped
    if missing and not failed:  # a failed setUpClass reports itself, not its tests
        print("Found but never ran:", *sorted(missing), sep="\n  ")
    bad = bool(failed or missing)
    print(f"Ran {len(timings)} tests ({len(skipped)} skipped) in "
          f"{time.perf_counter() - started:.1f}s on {args.jobs} workers: "
          f"{'FAILED' if bad else 'OK'}")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
