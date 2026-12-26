# Changes

## Unreleased

Added a matched comparison in two public studies and a separate simulation. The offline reader compares feature selection inside and outside donor folds. Saved margins support a fresh summary of 6,432 folds.

Open `audit/index.html` from the extracted repository. The [paper](PAPER.md) describes which observations support the headline and where the comparison stops. With Python 3.12, NumPy and pytest installed, run `python -m pytest -q tests/test_matched.py`.

## Earlier work

The [README](README.md) retains the original study and its reproduction instructions. The new analysis has separate results.
