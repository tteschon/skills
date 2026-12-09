"""Monthly revenue report from the billing CSV export."""
import csv
import sys


def totals(path):
    by_month = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            month = row["date"][:7]
            by_month[month] = by_month.get(month, 0.0) + float(row["amount"])
    return by_month


if __name__ == "__main__":
    for month, amount in sorted(totals(sys.argv[1]).items()):
        print(f"{month}\t{amount:.2f}")
