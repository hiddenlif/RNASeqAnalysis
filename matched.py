"""Retrospective paired feature-selection audit. See docs/MATCHED_PLAN.md."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import urllib.request
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
K = (10, 100, 1000)
SECOND = "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE60nnn/GSE60424/"
FILES = {
    "meta.gz": (SECOND + "matrix/GSE60424_series_matrix.txt.gz",
                "1a6952162dfd4cc5434be285907d0b82324c2babd36eabe3e7c98fab9827ab73"),
    "counts.gz": (SECOND + "suppl/GSE60424_GEOSubmit_FC1to11_normalized_counts.txt.gz",
                  "a90fcaf97c8c9eec34098ba84c9ee2cbb80dbf58c03de7958960ee0e57eee814")
}
for name, info in json.loads((ROOT / "data/sources.json").read_text()).items():
    if name.endswith(".gz"):
        FILES["first.gz" if "matrix" in name else "tpm.gz"] = info["url"], info["sha256"]


def acquire(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        path = folder / name
        if not path.exists():
            with urllib.request.urlopen(url, timeout=90) as response:
                content = response.read()
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError(url)
            path.write_bytes(content)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(path)


def paired_records(path, first):
    """Validate aligned GEO fields before selecting either member of any pair."""
    with gzip.open(path, "rt") as stream:
        rows = [r for r in csv.reader(stream, delimiter="\t") if r and r[0].startswith("!Sample_")]

    def one(tag, prefix=None):
        candidates = [r[1:] for r in rows if r[0] == "!Sample_" + tag
                      and (prefix is None or len(r) > 1 and r[1].startswith(prefix))]
        if len(candidates) != 1 or not candidates[0]:
            raise ValueError(f"Ambiguous or missing field: {tag} {prefix or ''}")
        return candidates[0]

    titles = one("title")
    accessions = one("geo_accession")
    if len(set(accessions)) != len(accessions) or any(not a.startswith("GSM") or not a[3:].isdigit() for a in accessions):
        raise ValueError("Invalid or duplicate sample accession")
    groups = defaultdict(dict)
    if first:
        descriptions = [r[1:] for r in rows if r[0] == "!Sample_description" and len(r) > 1 and ":" not in r[1]]
        if len(descriptions) != 1:
            raise ValueError("Ambiguous description")
        keys, state_field, type_field = descriptions[0], "disease status", "cell type"
        labels = ["cell type: Natural killer cells", "cell type: Naive B cells"]
        donors = [t.split("_")[0] for t in titles]
        status = "disease status: healthy"
    else:
        keys, state_field, type_field = titles, "diseasestatus", "celltype"
        labels = ["celltype: NK", "celltype: B-cells"]
        donors = one("characteristics_ch1", "donorid: ")
        status = "diseasestatus: Healthy Control"

    eligible = one("characteristics_ch1", state_field + ": ")
    types = one("characteristics_ch1", type_field + ": ")
    columns = zip(titles, keys, donors, eligible, types, accessions, strict=True)
    for index, (title, key, donor, state, label, accession) in enumerate(columns, 1):
        if not state.startswith(state_field + ": ") or not label.startswith(type_field + ": "):
            raise ValueError("Misaligned eligibility fields")
        if state != status or label not in labels:
            continue
        if any(not value.strip() or value != value.strip() for value in (key, donor, title)):
            raise ValueError("Blank or padded grouping value")
        if first:
            if title.rsplit("_rep", 1)[0] != key or key != donor + ["_NK", "_B_naive"][labels.index(label)]:
                raise ValueError("Title and description disagree")
        elif not donor.startswith("donorid: ") or not donor.removeprefix("donorid: ").isdigit():
            raise ValueError("Invalid donor code")
        if label in groups[donor]:
            raise ValueError("Duplicate member within donor")
        groups[donor][label] = dict(accession=accession, key=key, metadata_column=index, label=label)
    if len(groups) != 4 or any(set(group) != set(labels) for group in groups.values()):
        raise ValueError("Expected four complete distinct pairs")
    selected = [dict(groups[donor][label], group=i) for i, donor in enumerate(sorted(groups)) for label in labels]
    if len({r["key"] for r in selected}) != 8:
        raise ValueError("Reused matrix key")
    return selected


def pairs(path, first):
    return [row["key"] for row in paired_records(path, first)]


def matrix_positions(path, keys):
    with gzip.open(path, "rt") as stream:
        header = next(stream).rstrip("\r\n").split("\t")
    if len(keys) != 8 or len(set(keys)) != 8 or any(not key or header.count(key) != 1 for key in keys):
        raise ValueError("Ambiguous matrix columns")
    return [header.index(key) for key in keys]


def differences(path, keys):
    columns = matrix_positions(path, keys)
    with gzip.open(path, "rt") as stream:
        next(stream)
        values = np.loadtxt(stream, delimiter="\t", usecols=columns)
    if not np.isfinite(values).all() or values.min() < 0:
        raise ValueError("Invalid matrix")
    logged = np.log2(1 + values.T)
    return logged[::2] - logged[1::2]


def rank(vector):
    return np.argsort(-np.abs(vector), kind="stable")[:max(K)]


def scores(data):
    invalid = rank(data.mean(axis=0))
    for held, test in enumerate(data):
        weights = np.delete(data, held, axis=0).mean(axis=0)
        valid = rank(weights)
        for k in K:
            margins = [np.sum(weights[idx[:k]] * test[idx[:k]]) for idx in (valid, invalid)]
            yield k, held, *margins


def runs(folder):
    for study, metadata, matrix in [("GSE107011", "first.gz", "tpm.gz"), ("GSE60424", "meta.gz", "counts.gz")]:
        keys = pairs(folder / metadata, study == "GSE107011")
        data = differences(folder / matrix, keys)
        print(study, data.shape, flush=True)
        for n in (3, 4):
            for subset in itertools.combinations(range(4), n):
                block = data[list(subset)]
                group = "".join(map(str, subset))
                yield study, n, "observed", group, "0", block
                for i, signs in enumerate(itertools.product((1, -1), repeat=n)):
                    yield study, n, "permuted", group, str(i), block * np.array(signs)[:, None]
    rng = np.random.default_rng(60424)
    for i in range(256):
        data = rng.standard_normal((4, 20000))
        for n in (3, 4):
            yield "synthetic", n, "noise", "0123"[:n], str(i), data[:n]


def summarize(rows):
    groups = defaultdict(list)
    for study, n, k, control, group, run, held, a, b in rows:
        groups[study, int(n), int(k), control].append((group, run, int(held), float(a), float(b)))
    for key, entries in sorted(groups.items()):
        n = key[1]
        entries.sort()
        ids = {(g, r, h) for g, r, h, _, _ in entries}
        count = len({(g, r) for g, r, _ in ids})
        if len(entries) != len(ids) or len(ids) != n * count or any(h not in range(n) for _, _, h in ids):
            raise ValueError("Incomplete folds")
        margins = np.array([e[-2:] for e in entries]).reshape(count, n, 2)
        if not np.isfinite(margins).all():
            raise ValueError("Invalid margin")
        rates = ((np.sign(margins) + 1) / 2).mean(axis=1)
        delta = rates[:, 1] - rates[:, 0]
        limits = np.quantile(delta, [.025, .975], method="inverted_cdf")
        yield *key, count, len(entries), *rates.mean(axis=0), delta.mean(), *limits


def generate(folder, out):
    acquire(folder)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "folds.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("study,donors,k,control,subset,run,held,clean_margin,leaky_margin".split(","))
        for study, n, control, group, run, block in runs(folder):
            for k, held, a, b in scores(block):
                writer.writerow([study, n, k, control, group, run, held, float(a), float(b)])
    with (out / "folds.csv").open() as stream, (out / "summary.csv").open("w", newline="") as dest:
        writer = csv.writer(dest, lineterminator="\n")
        writer.writerow("study,donors,k,control,runs,folds,clean,leaky,delta,low,high".split(","))
        reader = csv.reader(stream)
        next(reader)
        writer.writerows(summarize(reader))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    generate(args.cache, args.output)
