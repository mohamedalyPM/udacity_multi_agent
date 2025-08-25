# agents/smol_tools.py
from __future__ import annotations
from typing import Any, Dict
try:
    from smolagents import tool
except Exception:
    # Allow import even if smolagents isn't installed yet (for grading envs)
    def tool(fn): 
        return fn

# Import the orchestrator helpers we already built
from project_starter import (
    orchestrator_quote,
    orchestrator_finalize,
    orchestrator_reorder,
)

@tool
def tool_quote(item_name: str, quantity: int, as_of: str) -> Dict[str, Any]:
    """Return a customer-friendly quote with price and availability for an item.
    Args:
        item_name: e.g. "A4 paper".
        quantity: number of sheets requested.
        as_of: ISO date 'YYYY-MM-DD'.
    """
    return orchestrator_quote(item_name, int(quantity), as_of)

@tool
def tool_finalize(item_name: str, quantity: int, as_of: str) -> Dict[str, Any]:
    """Finalize an order by recording a sale if stock is sufficient.
    Args:
        item_name: e.g. "A4 paper".
        quantity: number of sheets to sell.
        as_of: ISO date 'YYYY-MM-DD'.
    """
    return orchestrator_finalize(item_name, int(quantity), as_of)

@tool
def tool_restock(item_name: str, quantity: int, unit_cost: float, as_of: str) -> Dict[str, Any]:
    """Place a supplier stock order and report ETA (side effect).
    Args:
        item_name: e.g. "A4 paper".
        quantity: number of sheets to order.
        unit_cost: cost per sheet, e.g. 0.02.
        as_of: ISO date 'YYYY-MM-DD'.
    """
    return orchestrator_reorder(item_name, int(quantity), float(unit_cost), as_of)
