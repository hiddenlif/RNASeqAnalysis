import csv
import itertools
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import pytest

from matched import scores, summarize

BASE = Path(__file__).resolve().parents[1] / "reports/audit"


def test_held_out_coordinate_can_only_enter_invalid_ranking():
    x = np.zeros((3, 1001))
    x[1:, :10] = 2
    x[1:, -1] = 1
    x[0, -1] = 10
    assert next(scores(x)) == (10, 0, 0, 10)
    x[0] *= -1
    assert next(scores(x)) == (10, 0, 0, -10)


def test_incomplete_pair_audit():
    with pytest.raises(ValueError):
        list(summarize([("test", 3, 10, "noise", "012", "0", 1, 0, 0)]))


def test_saved_results_independent_recount():
    raw = defaultdict(dict)
    with (BASE / "folds.csv").open() as f:
        for s, n, k, c, g, r, h, a, b in list(csv.reader(f))[1:]:
            group = raw[s, int(n), int(k), c]
            key = g, int(r), int(h)
            assert key not in group
            assert math.isfinite(float(a)) and math.isfinite(float(b))
            group[key] = tuple(1 if x > 0 else 0.5 if x == 0 else 0 for x in map(float, [a, b]))
    with (BASE / "summary.csv").open() as f:
        summary = list(csv.reader(f))[1:]
    assert len(summary) == len(raw) == 30
    for s, size, budget, c, runs, folds, *reported in summary:
        n = int(size)
        group = raw.pop((s, n, int(budget), c))
        if s == "synthetic":
            assert c == "noise"
            subsets = ["0123"[:n]]
            reps = 256
        else:
            assert s in ("GSE107011", "GSE60424")
            subsets = ["".join(p) for p in itertools.combinations("0123", n)]
            reps = {"permuted": 2**n, "observed": 1}[c]
        assert len(group) == int(folds) == int(runs) * n == reps * len(subsets) * n
        effects = []
        for subset in subsets:
            for run in range(reps):
                pairs = [group[subset, run, h] for h in range(n)]
                effects.append(sum(b-a for a,b in pairs) / n)
                if c == "permuted":
                    for h, (a,b) in enumerate(pairs):
                        assert group[subset, run ^ (1 << (n-1-h)), h][0] == 1-a
                        assert group[subset, reps-1-run, h] == (a,b)
        effects.sort()
        means = [sum(column)/len(group) for column in zip(*group.values())]
        endpoints = [effects[math.ceil(p*len(effects))-1] for p in (.025,.975)]
        assert list(map(float, reported)) == pytest.approx([*means, means[1]-means[0], *endpoints])
    assert not raw
