"""Rebuild with --write or verify the browser copy of the evidence."""
import argparse
import json
import csv
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'reports/audit/summary.csv'
TARGET=ROOT/'audit/data.js'


def render():
    with SOURCE.open(encoding='utf8',newline='') as f:
        data=[{k:v if k in ('study','control') else float(v) for k,v in row.items()}
              for row in csv.DictReader(f)]
    return 'window.AUDIT = '+json.dumps(data,separators=(',',':'),allow_nan=False)+';\n'


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    contents=render()
    if ap.parse_args().write:
        TARGET.write_bytes(contents.encode())
    if contents!=TARGET.read_text(encoding='utf8'):
        raise SystemExit('Browser data differ from '+SOURCE.name)
    print('Verified',TARGET.name)
