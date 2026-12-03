"""Finance's weekly settlement export."""
import argparse
import csv
import json
import sys


def summarize(rows):
    totals = {"settled": 0, "reversed": 0}
    for row in rows:
        totals[row["status"]] += int(row["amount_cents"])
    return totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("--format", choices=("csv", "json"), default="json")
    args = parser.parse_args()
    with open(args.input, newline="", encoding="utf-8") as handle:
        totals = summarize(csv.DictReader(handle))
    if args.format == "csv":
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("status", "amount_cents"))
        writer.writerows(totals.items())
    else:
        print(json.dumps(totals))


if __name__ == "__main__":
    main()
