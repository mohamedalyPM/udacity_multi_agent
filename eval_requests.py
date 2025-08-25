# eval_requests.py
"""
Run a very small evaluation over quote_requests_sample.csv and write test_results.csv.
Beginner-friendly: simple parsing and routing to our orchestrators.

Usage:
  python eval_requests.py
"""

from __future__ import annotations
import csv
import json
import os
import re
from typing import List, Tuple

import project_starter as ps


KNOWN_ITEMS = [
    "A4 glossy paper",
    "A4 paper",
    "A3 paper",
    "cardstock",
]

# simple alias mapping from free text to our known SKUs
ALIASES = {
    "printer paper": "A4 paper",
    "colored paper": "A4 paper",
    "colour paper": "A4 paper",
    "poster paper": "A3 paper",
    "card stock": "cardstock",
}

MAX_REORDER_PER_REQUEST = 10000


def _to_int(s: str) -> int:
    return int(s.replace(",", "").strip())

def parse_deadline(text: str) -> str | None:
    """
    Find a customer deadline like:
      - "delivered by April 15, 2025"
      - "deliver by 04/15/25"
    Return ISO date 'YYYY-MM-DD' or None.
    """
    import re
    from datetime import datetime
    t = text.lower()

    # e.g., "by April 15, 2025"
    m1 = re.search(r"\bby\s+([a-z]+)\s+(\d{1,2}),\s*(\d{4})", t)
    if m1:
        try:
            dt = datetime.strptime(f"{m1.group(1)} {m1.group(2)} {m1.group(3)}", "%B %d %Y")
            return dt.strftime("%Y-%m-%d")
        except Exception:
            pass

    # e.g., "by 04/15/25"
    m2 = re.search(r"\bby\s+(\d{1,2}/\d{1,2}/\d{2})\b", t)
    if m2:
        try:
            dt = datetime.strptime(m2.group(1), "%m/%d/%y")
            return dt.strftime("%Y-%m-%d")
        except Exception:
            pass
    return None



def parse_items(request_text: str) -> List[Tuple[str, int]]:
    """
    Extract (item_name, quantity_in_sheets) pairs from free text.
    Supports:
      - "500 sheets of A4 paper"
      - "3 reams of printer paper"  (1 ream = 500 sheets)
      - phrases with adjectives/parentheses, e.g. "heavy cardstock (white)"
      - aliases (poster/printer/colored -> mapped)
    """
    text = request_text.lower()
    results: List[Tuple[str, int]] = []

    def _clean_item_phrase(raw: str) -> str:
        # drop parentheticals and extra whitespace
        import re as _re
        s = _re.sub(r"\([^)]*\)", "", raw).strip()
        return " ".join(s.split())

    def _map_to_sku(name_lower: str) -> str | None:
        # alias by substring (e.g., "colorful poster paper" -> "A3 paper")
        for a, sku in ALIASES.items():
            if a in name_lower:
                return sku
        # direct known items by substring
        for sku in KNOWN_ITEMS:
            if sku.lower() in name_lower:
                return sku
        return None

    # pattern: "500 sheets of <phrase>[,.; end]"
    pat_sheets = re.compile(r"(\d[\d,]*)\s*(?:sheet|sheets)\s+of\s+([a-z0-9\"'\-\s\(\)]+?)(?=,|\.|;|\n|$)")
    for qty_s, raw in pat_sheets.findall(text):
        qty = int(qty_s.replace(",", ""))
        name = _clean_item_phrase(raw)
        sku = _map_to_sku(name)
        if sku:
            results.append((sku, qty))

    # pattern: "3 reams of <phrase>"
    pat_reams = re.compile(r"(\d[\d,]*)\s*(?:ream|reams)\s+of\s+([a-z0-9\"'\-\s\(\)]+?)(?=,|\.|;|\n|$)")
    for qty_s, raw in pat_reams.findall(text):
        qty = int(qty_s.replace(",", "")) * 500
        name = _clean_item_phrase(raw)
        sku = _map_to_sku(name)
        if sku:
            results.append((sku, qty))

    return results



def main() -> None:
    # Ensure DB is ready
    ps.init_database(ps.db_engine)

    src = "quote_requests_sample.csv"
    dst = "test_results.csv"
    MAX_REORDER_PER_REQUEST = 10000  # cap so not all requests get auto-fulfilled

    if not os.path.exists(src):
        raise SystemExit(f"Missing input CSV: {src}")

    out_rows: List[dict] = []

    with open(src, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            job = row.get("job", "")
            event = row.get("event", "")
            req = row.get("request", "")
            req_date = row.get("request_date", "")

            # normalize date: "MM/DD/YY" -> "YYYY-MM-DD"
            try:
                from datetime import datetime
                as_of = datetime.strptime(req_date, "%m/%d/%y").strftime("%Y-%m-%d")
            except Exception:
                as_of = "2025-01-01"

            items = parse_items(req)

            # If nothing recognized → record one row explaining unfulfilled
            if not items:
                out_rows.append({
                    "job": job,
                    "event": event,
                    "request_date_iso": as_of,
                    "item_name": "",
                    "requested_qty": 0,
                    "unit_price": "",
                    "total_price": "",
                    "fulfilled": False,
                    "reason": "no recognizable paper item",
                })
                continue

            # Extract any customer deadline from the free text (ISO if present)
            deadline_iso = parse_deadline(req)

            for item_name, qty in items:
                # 1) Quote and check availability
                q_summary = ps.orchestrator_quote(item_name, qty, as_of)
                can = bool(q_summary.get("can_fulfill_immediately"))
                q = q_summary.get("quote", {}) or {}

                if can:
                    # 2a) Enough stock: finalize the sale
                    f_summary = ps.orchestrator_finalize(item_name, qty, as_of)
                    q = f_summary.get("quote", {}) or q
                    out_rows.append({
                        "job": job,
                        "event": event,
                        "request_date_iso": as_of,
                        "item_name": item_name,
                        "requested_qty": qty,
                        "unit_price": q.get("unit_price", ""),
                        "total_price": q.get("total_price", ""),
                        "fulfilled": True,
                        "reason": "",
                    })
                    continue

                # 2b) Not enough stock: compute missing & ETA
                available = int(q_summary.get("stock_available", 0))
                missing = max(0, int(qty) - available)
                eta = ps.InventoryAgent().eta(as_of, missing) if missing > 0 else None

                # 3) If ETA is on/before customer's deadline, reorder (capped), then try finalize
                if deadline_iso and eta and eta <= deadline_iso and missing > 0:
                    to_order = min(missing, MAX_REORDER_PER_REQUEST)
                    if to_order > 0:
                        ps.orchestrator_reorder(item_name, to_order, 0.02, as_of)

                    # Re-check availability after reorder (simple model)
                    q2 = ps.orchestrator_quote(item_name, qty, as_of)
                    if q2.get("can_fulfill_immediately"):
                        f_summary = ps.orchestrator_finalize(item_name, qty, as_of)
                        q = f_summary.get("quote", {}) or q
                        reason = f"reordered {to_order} (ETA {eta} ≤ deadline {deadline_iso})"
                        out_rows.append({
                            "job": job,
                            "event": event,
                            "request_date_iso": as_of,
                            "item_name": item_name,
                            "requested_qty": qty,
                            "unit_price": q.get("unit_price", ""),
                            "total_price": q.get("total_price", ""),
                            "fulfilled": True,
                            "reason": reason,
                        })
                    else:
                        out_rows.append({
                            "job": job,
                            "event": event,
                            "request_date_iso": as_of,
                            "item_name": item_name,
                            "requested_qty": qty,
                            "unit_price": q.get("unit_price", ""),
                            "total_price": q.get("total_price", ""),
                            "fulfilled": False,
                            "reason": f"insufficient stock after capped reorder (ordered {to_order}, needed {missing}, ETA {eta})",
                        })
                else:
                    out_rows.append({
                        "job": job,
                        "event": event,
                        "request_date_iso": as_of,
                        "item_name": item_name,
                        "requested_qty": qty,
                        "unit_price": q.get("unit_price", ""),
                        "total_price": q.get("total_price", ""),
                        "fulfilled": False,
                        "reason": f"insufficient stock (ETA {eta})" if eta else "insufficient stock",
                    })

    # Write results
    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "job",
                "event",
                "request_date_iso",
                "item_name",
                "requested_qty",
                "unit_price",
                "total_price",
                "fulfilled",
                "reason",
            ],
        )
        writer.writeheader()
        writer.writerows(out_rows)

    print("=== EVALUATION SUMMARY ===")
    print(json.dumps({
        "rows_written": len(out_rows),
        "csv_out": os.path.abspath(dst),
    }, indent=2))




if __name__ == "__main__":
    main()
