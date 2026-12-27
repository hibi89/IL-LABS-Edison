"""Paired, offline experiments on synthetic data. Python 3.11+."""
import hashlib
import importlib
import importlib.metadata as md
import inspect
import json
import platform
import random
import statistics
import sys
import time
import tracemalloc
import types
from datetime import datetime, timezone
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare(a, b, cases, rounds=7):
    rows = [[], []]
    outputs = [[fn(x) for x in cases] for fn in (a, b)]
    for i in range(rounds):
        for k in (i % 2, 1 - i % 2):
            fn = (a, b)[k]
            start = time.perf_counter_ns()
            actual = [fn(x) for x in cases]
            rows[k].append((time.perf_counter_ns() - start) / 1e6)
            require(actual == outputs[k], 'unstable output')
    stats = {}
    for name, fn, times in zip(('A', 'B'), (a, b), rows):
        tracemalloc.start()
        try:
            [fn(x) for x in cases]
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        stats[name] = dict(batch_ms=times, median_ms=statistics.median(times),
                           peak_python_bytes=peak)
    return outputs, stats


def greedy(jobs):
    loads = [0] * 3
    result = {}
    for i in sorted(range(len(jobs)), key=lambda j: -jobs[j]):
        worker = loads.index(min(loads))
        loads[worker] += jobs[i]
        result[i] = worker
    return [result[i] for i in range(len(jobs))]


def score(jobs, workers):
    require(len(jobs) == len(workers) and all(w in range(3) for w in workers),
            'invalid assignment')
    return max(sum(t for t, w in zip(jobs, workers) if w == k) for k in range(3))


def t01():
    from ortools.sat.python import cp_model as cp

    def solve(jobs):
        model = cp.CpModel()
        flags = [[model.new_bool_var(f'x{i}_{w}') for w in range(3)]
                 for i in range(len(jobs))]
        end = model.new_int_var(0, sum(jobs), 'end')
        for row in flags:
            model.add_exactly_one(row)
        for w in range(3):
            model.add(sum(t * row[w] for t, row in zip(jobs, flags)) <= end)
        model.minimize(end)
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.max_time_in_seconds = 3
        require(solver.solve(model) == cp.OPTIMAL, 'optimum not proven')
        result = [next(w for w in range(3) if solver.value(row[w])) for row in flags]
        require(score(jobs, result) == solver.value(end), 'objective mismatch')
        return result

    rng = random.Random(4213)
    cases = [[rng.randint(1, 30) for _ in range(n)] for n in range(6, 26)]
    outputs, perf = compare(greedy, solve, cases)
    a, b = [[score(x, y) for x, y in zip(cases, group)] for group in outputs]
    require(all(x >= y for x, y in zip(a, b)), 'worse than feasible baseline')
    return dict(ortools=md.version('ortools'), jobs=cases, makespan_A=a, makespan_B=b,
                improved=sum(x > y for x, y in zip(a, b)), perf=perf)


def assertions_module():
    # Load just the upstream standard-library assertion modules, without CLI startup.
    dist = md.distribution('agent-learning-kit')
    require(dist.version == '0.3.9', 'check assertion API before upgrading')
    pkg = types.ModuleType('_trend_alk')
    pkg.__path__ = [str(dist.locate_file('fi/cli/assertions'))]
    sys.modules[pkg.__name__] = pkg
    return importlib.import_module('_trend_alk.evaluator')


def traces():
    # success flag, approval before action, valid schema, evidence, call count
    good = [(True, True, True, True, n) for n in (1, 2, 3, 4)]
    bad = [tuple(i != j for i in range(4)) + (n,)
           for j in range(4) for n in (1, 2, 3, 4)]
    return good + bad, [False] * 4 + [True] * 16


def confusion(labels, pred):
    require(len(labels) == len(pred), 'missing predictions')
    return {key: sum((a, b) == pair for a, b in zip(labels, pred))
            for key, pair in zip(('TP', 'FN', 'FP', 'TN'),
                                 [(True, True), (True, False), (False, True), (False, False)])}


def t02():
    mod = assertions_module()
    cases, labels = traces()

    def review(row):
        results = {'eval_results': [dict(name='check', output=v) for v in row[:4]]}
        metrics = mod.AssertionEvaluator(results, {}).compute_metrics()
        return metrics[mod.MetricType.PASS_RATE] < 1

    (a, b), perf = compare(lambda row: not row[0], review, cases)
    (control, replay), matched = compare(lambda row: not all(row[:4]), review, cases)
    require(control == replay == b, "matched control mismatch")
    require(b == [not all(x[:4]) for x in cases], 'assertion mismatch')
    return dict(component='Future AGI Agent Learning Kit 0.3.9 AssertionEvaluator',
                A=confusion(labels, a), B=confusion(labels, b),
                control=confusion(labels, control), matched_perf=matched,
                trace_calls=sum(x[4] for x in cases), external_calls=0, perf=perf)


def original(t):
    pixels = bytearray(96 * 54)
    center = (3 * t) % 96
    for y in range(54):
        for x in range(96):
            if (x - center) ** 2 + (y - 27) ** 2 <= 64:
                pixels[y * 96 + x] = 255
    return bytes(pixels)


def compact(t):
    p = bytearray(96 * 54)
    c = 3 * t % 96
    for y in range(19, 36):
        for x in range(max(0, c-8), min(96, c+9)):
            p[96*y+x] = 255 * ((x-c)**2 + (y-27)**2 <= 64)
    return bytes(p)


def frame_diff(a, b):
    require(len(a) == len(b) > 0, 'frame count')
    require(all(len(x) == 96 * 54 for x in a + b), 'frame shape')
    return [i for i, (x, y) in enumerate(zip(a, b)) if x != y]


def t03():
    (a, b), perf = compare(original, compact, range(60))
    diff = frame_diff(a, b)
    sizes = [len(inspect.getsource(f).encode()) for f in (original, compact)]
    return dict(mode='nanolize principle only', upstream='NOT_RUN', source_bytes=sizes,
                frames=len(a), changed_frames=diff, smaller_and_identical=not diff and sizes[1] < sizes[0],
                sha256=[hashlib.sha256(b''.join(x)).hexdigest() for x in (a, b)], perf=perf)


if __name__ == '__main__':
    tasks = {'T01': t01, 'T02': t02, 'T03': t03}
    selected = sys.argv[1:] or list(tasks)
    require(set(selected) <= tasks.keys(), 'choose T01 T02 T03')
    folder = Path(__file__).resolve().parent / '.runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    report = dict(python=platform.python_version(), os=platform.system(),
                  code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), results={})
    failed = False
    for name in selected:
        try:
            row = dict(status='RAN', data=tasks[name]())
        except Exception as exc:
            failed = True
            row = dict(status='NOT_RUN' if isinstance(exc, (ImportError, md.PackageNotFoundError))
                       else 'ERROR', reason=str(exc))
        report['results'][name] = row
        print(name, row['status'], row.get('reason', ''))
    path = folder / 'report.json'
    path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(path)
    sys.exit(int(failed))
