# Beaver's Choice Paper Co — Multi-Agent System (smolagents)

## 1) Overview
- **Framework:** smolagents (tools + optional LLM).
- **Agents (≤5):** Orchestrator, Inventory, Quoting, Sales.
- **I/O:** text only; DB via starter helpers (SQLite).
- **Deliverables:** Diagram (Mermaid), Source (your repo), Evaluation CSV + validation.

## 2) Architecture
- **Orchestrator:** routes requests; calls Inventory (stock/ETA), Quoting (pricing), Sales (finalize or reorder if allowed).
- **Inventory Agent:** uses `get_all_inventory`, `get_stock_level`, `get_supplier_delivery_date`; explicit reorder uses `create_transaction(..., "stock_orders")`.
- **Quoting Agent:** uses `search_quote_history` (fallback base), applies simple bulk discount (≥50 units, 3%).
- **Sales Agent:** uses `create_transaction(..., "sales")`, and snapshots with `get_cash_balance`.
- **Tools used (all required by rubric):**
  - `create_transaction`, `get_all_inventory`, `get_stock_level`,
  - `get_supplier_delivery_date`, `get_cash_balance`,
  - `generate_financial_report`, `search_quote_history`.

## 3) Evaluation
- Dataset: `quote_requests_sample.csv`
- Script: `eval_requests.py` → outputs `test_results.csv`
- **Validation:** `validate_results.py`  
  Example run (your results may vary with DB state):
  - `rows_total`: 34  
  - `rows_fulfilled`: ≥ 3 (e.g., 25)  
  - `cash_changes_inferred`: ≥ 3 (e.g., 39)  
  - **Not all fulfilled:** true (some large orders capped)
- Notes:
  - If stock < requested but **ETA ≤ customer deadline**, we reorder (capped at 10,000 sheets/request) then finalize.
  - Very large orders remain unfulfilled with a clear reason.

## 4) Customer-Facing Output Policy
- Quote responses include: item, qty, unit price, total, availability/ETA, short rationale (e.g., bulk discount).
- We avoid exposing internals (exact margins, stack traces, keys).

## 5) Future Improvements
- Smarter pricing using historical elasticity / tiers per item.
- Reorder policy: lead-time aware lot sizing, safety stock, and budget checks.
- NER-based parsing for richer free-text items & units.
- Add delivery window selection and partial-ship options.
