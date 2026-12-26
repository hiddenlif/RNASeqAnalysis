"""Bundle public pairing provenance and saved margins for the offline reader."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

from matched import acquire, matrix_positions, paired_records

REPORT = BASE / "reports/audit"
PAIRING = REPORT / "pairing.csv"
BUNDLE = BASE / "audit/folds.js"


def rebuild(folder):
    acquire(folder)
    result = []
    for study, meta, table in [("GSE107011", "first.gz", "tpm.gz"), ("GSE60424", "meta.gz", "counts.gz")]:
        rows = paired_records(folder / meta, study == "GSE107011")
        columns = matrix_positions(folder / table, [r["key"] for r in rows])
        for row, column in zip(rows, columns, strict=True):
            result.append(dict(study=study, **row, matrix_column=column))
    return result


def bundle():
    studies = defaultdict(list)
    groups = defaultdict(list)
    with PAIRING.open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            studies[row.pop("study")].append(row)
    if set(studies) != {"GSE107011", "GSE60424"}:
        raise ValueError("Unexpected studies")
    for study, rows in studies.items():
        if [r["group"] for r in rows] != list("00112233"):
            raise ValueError("Missing group or pair")
        for field in ("accession", "key", "metadata_column", "matrix_column"):
            if len({r[field] for r in rows}) != 8:
                raise ValueError(f"Repeated field in {study}: {field}")
    with (REPORT / "folds.csv").open(encoding="utf8", newline="") as stream:
        for study, n, k, control, subset, run, held, clean, leaky in list(csv.reader(stream))[1:]:
            groups["|".join([study, n, k, control])].append([subset, int(run), int(held), float(clean), float(leaky)])
    with (REPORT / "summary.csv").open(encoding="utf8", newline="") as stream:
        summary = {"|".join(row[:4]): int(row[5]) for row in list(csv.reader(stream))[1:]}
    if {key: len(rows) for key, rows in groups.items()} != summary:
        raise ValueError("Missing or extra fold rows")
    payload = json.dumps(dict(studies=studies, groups=groups), separators=(",", ":"), allow_nan=False)
    return "window.MATCHED_TRACE=" + payload + ";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Rebuild selected sample mappings from the pinned GEO files")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.cache:
        rows = rebuild(args.cache)
        if args.check:
            with PAIRING.open(newline="") as stream:
                if list(csv.DictReader(stream)) != [{k: str(v) for k, v in row.items()} for row in rows]:
                    raise ValueError("Deposited sample mapping differs from snapshot")
        else:
            with PAIRING.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
    js = bundle()
    if args.check:
        if BUNDLE.read_text(encoding="utf8") != js:
            raise ValueError("Offline trace differs from saved records")
    else:
        BUNDLE.write_bytes(js.encode())
    print("Verified two pairing maps, 16 source records and all fold groups")


if __name__ == "__main__":
    main()
