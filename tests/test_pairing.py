"""Adversarial metadata fixtures and local evidence trace checks."""
import csv
import gzip
import subprocess
import sys
from pathlib import Path

import pytest

from matched import matrix_positions, paired_records

ROOT = Path(__file__).resolve().parents[1]


def synthetic(first):
    pairs = [(str(i), role) for i in (2, 4, 1, 3) for role in (1, 0)]
    if first:
        keys = [donor + ("_NK", "_B_naive")[role] for donor, role in pairs]
        labels = ["cell type: " + ("Natural killer cells", "Naive B cells")[role] for _, role in pairs]
        extra = ["!Sample_description", *keys]
        state = "disease status: healthy"
        titles = [key + "_rep1" for key in keys]
    else:
        extra = ["!Sample_characteristics_ch1", *["donorid: " + donor for donor, _ in pairs]]
        labels = ["celltype: " + ("NK", "B-cells")[role] for _, role in pairs]
        state = "diseasestatus: Healthy Control"
        titles = ["lib" + donor + str(role) for donor, role in pairs]
    return [["!Sample_title", *titles],
            ["!Sample_geo_accession", *[f"GSM{i}" for i in range(8)]], extra,
            ["!Sample_characteristics_ch1", *labels],
            ["!Sample_characteristics_ch1", *([state] * 8)]]


def write_gzip(path, rows):
    with gzip.open(path, "wt", newline="") as stream:
        csv.writer(stream, delimiter=chr(9)).writerows(rows)
    return path


@pytest.mark.parametrize("first", [False, True])
def test_scrambled_columns_recover_donor_orientation(first, tmp_path):
    source = synthetic(first)
    path = write_gzip(tmp_path / "series.gz", source)
    records = paired_records(path, first)
    assert [record["group"] for record in records] == [0, 0, 1, 1, 2, 2, 3, 3]
    assert [record["metadata_column"] for record in records] == [6, 5, 2, 1, 8, 7, 4, 3]
    assert records[0]["key"] == ("1_NK" if first else "lib10")
    assert records[0]["accession"] == "GSM5"
    shuffled = [[row[0], *reversed(row[1:])] for row in source]
    reordered = paired_records(write_gzip(path, shuffled), first)
    assert [record["key"] for record in reordered] == [r["key"] for r in records]


@pytest.mark.parametrize("first", [True, False])
@pytest.mark.parametrize("damage", ["reused_accession", "missing", "extra_label", "duplicate_key",
                                    "missing_member", "wrong_pair", "duplicate_member", "duplicate_status",
                                    "missing_group", "padded_key"])
def test_refuse_ambiguous_groups(first, damage, tmp_path):
    rows = synthetic(first)
    if damage == "reused_accession":
        rows[1][2] = rows[1][1]
    elif damage == "missing":
        rows[2].pop()
    elif damage == "extra_label":
        rows[3].append(rows[3][1])
    elif damage == "duplicate_key":
        rows[2 if first else 0][1] = rows[2 if first else 0][2]
    elif damage == "missing_member":
        rows[4][2] = rows[4][1].split(":")[0] + ": excluded"
    elif damage == "wrong_pair":
        rows[2][1] = rows[2][3]
    elif damage == "duplicate_member":
        rows[3][1] = rows[3][2]
    elif damage == "duplicate_status":
        rows.append(rows[4])
    elif damage == "missing_group":
        rows[2][1] = "" if first else "donorid: "
    elif damage == "padded_key":
        rows[0][2] += " "
    with pytest.raises(ValueError):
        paired_records(write_gzip(tmp_path / "series.gz", rows), first)


def test_reject_duplicate_or_absent_expression_headers(tmp_path):
    keys = list("abcdefgh")
    path = tmp_path / "columns.gz"
    assert matrix_positions(write_gzip(path, [["feature", *reversed(keys)]]), keys) == list(range(8, 0, -1))
    for altered in (keys[:-1], keys + ["a"], ["x"] + keys[1:]):
        with pytest.raises(ValueError):
            matrix_positions(write_gzip(path, [["feature", *altered]]), keys)


def test_snapshot_and_browser_margin_parity():
    subprocess.run([sys.executable, "scripts/build_trace.py", "--check"], cwd=ROOT, check=True)


def test_metadata_to_matrix_join_uses_keys_not_positions(tmp_path):
    rows = synthetic(False)
    source = write_gzip(tmp_path / "metadata.gz", rows)
    selected = paired_records(source, False)
    columns = [r["key"] for r in selected]
    header = ["feature", *reversed(columns)]
    positions = matrix_positions(write_gzip(tmp_path / "table.gz", [header]), columns)
    assert [header[i] for i in positions] == columns
    assert positions != [r["metadata_column"] for r in selected]


@pytest.mark.parametrize("bad_id", ["donorid: 3 ", "donorid: unknown", "donorid: 4: 1"])
def test_malformed_donorid_never_creates_valid_group(tmp_path, bad_id):
    rows = synthetic(False)
    rows[2][1] = rows[2][2] = bad_id
    with pytest.raises(ValueError):
        paired_records(write_gzip(tmp_path / "metadata.gz", rows), False)
