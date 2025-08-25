# validate_results.py
from __future__ import annotations
import csv, json, os, sys

CSV_PATH = "test_results.csv"

def main() -> None:
    if not os.path.exists(CSV_PATH):
        print(json.dumps({"ok": False, "error": f"Missing {CSV_PATH}."}, indent=2))
        sys.exit(1)

    rows = []
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)

    total = len(rows)
    fulfilled = sum(1 for r in rows if str(r.get("fulfilled", "")).strip().lower() == "true")
    # crude but safe lower-bound for cash changes: sales (fulfilled) + reorders mentioned
    reorders = sum(1 for r in rows if "reordered" in (r.get("reason", "").lower()))
    cash_changes_inferred = fulfilled + reorders
    not_all_fulfilled = fulfilled < total

    summary = {
        "ok": (fulfilled >= 3) and (cash_changes_inferred >= 3) and not_all_fulfilled,
        "csv_path": os.path.abspath(CSV_PATH),
        "rows_total": total,
        "rows_fulfilled": fulfilled,
        "cash_changes_inferred": cash_changes_inferred,
        "checks": {
            "at_least_three_fulfilled": fulfilled >= 3,
            "at_least_three_cash_changes": cash_changes_inferred >= 3,
            "not_all_fulfilled": not_all_fulfilled,
        },
    }
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
