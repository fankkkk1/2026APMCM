"""Synthetic arithmetic used only to validate local export and packaging."""
import csv
from pathlib import Path

root = Path(__file__).resolve().parents[1]
output = root / "results/values.csv"
output.parent.mkdir(exist_ok=True)
with output.open("w", encoding="utf-8", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["x", "x squared"])
    writer.writerows((x, x * x) for x in (1, 2, 3))
print("Synthetic arithmetic: 3 rows written; no real contest data used.")
