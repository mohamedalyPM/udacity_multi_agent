import pandas as pd
import numpy as np
import os
import time
import dotenv
import ast
import json
from sqlalchemy.sql import text
from datetime import datetime, timedelta
from typing import Dict, List, Union
from sqlalchemy import create_engine, Engine
import re
from datetime import datetime

# load .env (Vocareum/OpenAI keys, etc.)
dotenv.load_dotenv()


# Create an SQLite database
db_engine = create_engine("sqlite:///munder_difflin.db")

# List containing the different kinds of papers 
paper_supplies = [
    # Paper Types (priced per sheet unless specified)
    {"item_name": "A4 paper",                         "category": "paper",        "unit_price": 0.05},
    {"item_name": "Letter-sized paper",              "category": "paper",        "unit_price": 0.06},
    {"item_name": "Cardstock",                        "category": "paper",        "unit_price": 0.15},
    {"item_name": "Colored paper",                    "category": "paper",        "unit_price": 0.10},
    {"item_name": "Glossy paper",                     "category": "paper",        "unit_price": 0.20},
    {"item_name": "Matte paper",                      "category": "paper",        "unit_price": 0.18},
    {"item_name": "Recycled paper",                   "category": "paper",        "unit_price": 0.08},
    {"item_name": "Eco-friendly paper",               "category": "paper",        "unit_price": 0.12},
    {"item_name": "Poster paper",                     "category": "paper",        "unit_price": 0.25},
    {"item_name": "Banner paper",                     "category": "paper",        "unit_price": 0.30},
    {"item_name": "Kraft paper",                      "category": "paper",        "unit_price": 0.10},
    {"item_name": "Construction paper",               "category": "paper",        "unit_price": 0.07},
    {"item_name": "Wrapping paper",                   "category": "paper",        "unit_price": 0.15},
    {"item_name": "Glitter paper",                    "category": "paper",        "unit_price": 0.22},
    {"item_name": "Decorative paper",                 "category": "paper",        "unit_price": 0.18},
    {"item_name": "Letterhead paper",                 "category": "paper",        "unit_price": 0.12},
    {"item_name": "Legal-size paper",                 "category": "paper",        "unit_price": 0.08},
    {"item_name": "Crepe paper",                      "category": "paper",        "unit_price": 0.05},
    {"item_name": "Photo paper",                      "category": "paper",        "unit_price": 0.25},
    {"item_name": "Uncoated paper",                   "category": "paper",        "unit_price": 0.06},
    {"item_name": "Butcher paper",                    "category": "paper",        "unit_price": 0.10},
    {"item_name": "Heavyweight paper",                "category": "paper",        "unit_price": 0.20},
    {"item_name": "Standard copy paper",              "category": "paper",        "unit_price": 0.04},
    {"item_name": "Bright-colored paper",             "category": "paper",        "unit_price": 0.12},
    {"item_name": "Patterned paper",                  "category": "paper",        "unit_price": 0.15},

    # Product Types (priced per unit)
    {"item_name": "Paper plates",                     "category": "product",      "unit_price": 0.10},  # per plate
    {"item_name": "Paper cups",                       "category": "product",      "unit_price": 0.08},  # per cup
    {"item_name": "Paper napkins",                    "category": "product",      "unit_price": 0.02},  # per napkin
    {"item_name": "Disposable cups",                  "category": "product",      "unit_price": 0.10},  # per cup
    {"item_name": "Table covers",                     "category": "product",      "unit_price": 1.50},  # per cover
    {"item_name": "Envelopes",                        "category": "product",      "unit_price": 0.05},  # per envelope
    {"item_name": "Sticky notes",                     "category": "product",      "unit_price": 0.03},  # per sheet
    {"item_name": "Notepads",                         "category": "product",      "unit_price": 2.00},  # per pad
    {"item_name": "Invitation cards",                 "category": "product",      "unit_price": 0.50},  # per card
    {"item_name": "Flyers",                           "category": "product",      "unit_price": 0.15},  # per flyer
    {"item_name": "Party streamers",                  "category": "product",      "unit_price": 0.05},  # per roll
    {"item_name": "Decorative adhesive tape (washi tape)", "category": "product", "unit_price": 0.20},  # per roll
    {"item_name": "Paper party bags",                 "category": "product",      "unit_price": 0.25},  # per bag
    {"item_name": "Name tags with lanyards",          "category": "product",      "unit_price": 0.75},  # per tag
    {"item_name": "Presentation folders",             "category": "product",      "unit_price": 0.50},  # per folder

    # Large-format items (priced per unit)
    {"item_name": "Large poster paper (24x36 inches)", "category": "large_format", "unit_price": 1.00},
    {"item_name": "Rolls of banner paper (36-inch width)", "category": "large_format", "unit_price": 2.50},

    # Specialty papers
    {"item_name": "100 lb cover stock",               "category": "specialty",    "unit_price": 0.50},
    {"item_name": "80 lb text paper",                 "category": "specialty",    "unit_price": 0.40},
    {"item_name": "250 gsm cardstock",                "category": "specialty",    "unit_price": 0.30},
    {"item_name": "220 gsm poster paper",             "category": "specialty",    "unit_price": 0.35},
]

# Given below are some utility functions you can use to implement your multi-agent system

def generate_sample_inventory(paper_supplies: list, coverage: float = 0.4, seed: int = 137) -> pd.DataFrame:
    """
    Generate inventory for exactly a specified percentage of items from the full paper supply list.
    """
    np.random.seed(seed)
    num_items = int(len(paper_supplies) * coverage)
    selected_indices = np.random.choice(range(len(paper_supplies)), size=num_items, replace=False)
    selected_items = [paper_supplies[i] for i in selected_indices]

    inventory = []
    for item in selected_items:
        inventory.append({
            "item_name": item["item_name"],
            "category": item["category"],
            "unit_price": item["unit_price"],
            "current_stock": np.random.randint(200, 800),
            "min_stock_level": np.random.randint(50, 150)
        })
    return pd.DataFrame(inventory)

def init_database(db_engine: Engine, seed: int = 137) -> Engine:    
    """
    Set up the Munder Difflin database with all required tables and initial records.
    """
    try:
        transactions_schema = pd.DataFrame({
            "id": [],
            "item_name": [],
            "transaction_type": [],
            "units": [],
            "price": [],
            "transaction_date": [],
        })
        transactions_schema.to_sql("transactions", db_engine, if_exists="replace", index=False)

        initial_date = datetime(2025, 1, 1).isoformat()

        quote_requests_df = pd.read_csv("quote_requests.csv")
        quote_requests_df["id"] = range(1, len(quote_requests_df) + 1)
        quote_requests_df.to_sql("quote_requests", db_engine, if_exists="replace", index=False)

        quotes_df = pd.read_csv("quotes.csv")
        quotes_df["request_id"] = range(1, len(quotes_df) + 1)
        quotes_df["order_date"] = initial_date

        if "request_metadata" in quotes_df.columns:
            quotes_df["request_metadata"] = quotes_df["request_metadata"].apply(
                lambda x: ast.literal_eval(x) if isinstance(x, str) else x
            )
            quotes_df["job_type"] = quotes_df["request_metadata"].apply(lambda x: x.get("job_type", ""))
            quotes_df["order_size"] = quotes_df["request_metadata"].apply(lambda x: x.get("order_size", ""))
            quotes_df["event_type"] = quotes_df["request_metadata"].apply(lambda x: x.get("event_type", ""))

        quotes_df = quotes_df[[
            "request_id",
            "total_amount",
            "quote_explanation",
            "order_date",
            "job_type",
            "order_size",
            "event_type"
        ]]
        quotes_df.to_sql("quotes", db_engine, if_exists="replace", index=False)

        inventory_df = generate_sample_inventory(paper_supplies, seed=seed)

        initial_transactions = []
        initial_transactions.append({
            "item_name": None,
            "transaction_type": "sales",
            "units": None,
            "price": 50000.0,
            "transaction_date": initial_date,
        })
        for _, item in inventory_df.iterrows():
            initial_transactions.append({
                "item_name": item["item_name"],
                "transaction_type": "stock_orders",
                "units": item["current_stock"],
                "price": item["current_stock"] * item["unit_price"],
                "transaction_date": initial_date,
            })
        pd.DataFrame(initial_transactions).to_sql("transactions", db_engine, if_exists="append", index=False)

        inventory_df.to_sql("inventory", db_engine, if_exists="replace", index=False)
        return db_engine
    except Exception as e:
        print(f"Error initializing database: {e}")
        raise

def create_transaction(
    item_name: str,
    transaction_type: str,
    quantity: int,
    price: float,
    date: Union[str, datetime],
) -> int:
    """
    Record a transaction of type 'stock_orders' or 'sales'.
    """
    try:
        date_str = date.isoformat() if isinstance(date, datetime) else date
        if transaction_type not in {"stock_orders", "sales"}:
            raise ValueError("Transaction type must be 'stock_orders' or 'sales'")
        transaction = pd.DataFrame([{
            "item_name": item_name,
            "transaction_type": transaction_type,
            "units": quantity,
            "price": price,
            "transaction_date": date_str,
        }])
        transaction.to_sql("transactions", db_engine, if_exists="append", index=False)
        result = pd.read_sql("SELECT last_insert_rowid() as id", db_engine)
        return int(result.iloc[0]["id"])
    except Exception as e:
        print(f"Error creating transaction: {e}")
        raise

def get_all_inventory(as_of_date: str) -> Dict[str, int]:
    """
    Inventory snapshot as of a date.
    """
    query = """
        SELECT
            item_name,
            SUM(CASE
                WHEN transaction_type = 'stock_orders' THEN units
                WHEN transaction_type = 'sales' THEN -units
                ELSE 0
            END) as stock
        FROM transactions
        WHERE item_name IS NOT NULL
        AND transaction_date <= :as_of_date
        GROUP BY item_name
        HAVING stock > 0
    """
    result = pd.read_sql(query, db_engine, params={"as_of_date": as_of_date})
    return dict(zip(result["item_name"], result["stock"]))

def get_stock_level(item_name: str, as_of_date: Union[str, datetime]) -> pd.DataFrame:
    """
    Stock for one item as of date.
    """
    if isinstance(as_of_date, datetime):
        as_of_date = as_of_date.isoformat()
    stock_query = """
        SELECT
            item_name,
            COALESCE(SUM(CASE
                WHEN transaction_type = 'stock_orders' THEN units
                WHEN transaction_type = 'sales' THEN -units
                ELSE 0
            END), 0) AS current_stock
        FROM transactions
        WHERE item_name = :item_name
        AND transaction_date <= :as_of_date
    """
    return pd.read_sql(
        stock_query,
        db_engine,
        params={"item_name": item_name, "as_of_date": as_of_date},
    )

def get_supplier_delivery_date(input_date_str: str, quantity: int) -> str:
    """
    Supplier ETA based on quantity tiers.
    """
    print(f"FUNC (get_supplier_delivery_date): Calculating for qty {quantity} from date string '{input_date_str}'")
    try:
        input_date_dt = datetime.fromisoformat(input_date_str.split("T")[0])
    except (ValueError, TypeError):
        print(f"WARN (get_supplier_delivery_date): Invalid date format '{input_date_str}', using today as base.")
        input_date_dt = datetime.now()
    if quantity <= 10:
        days = 0
    elif quantity <= 100:
        days = 1
    elif quantity <= 1000:
        days = 4
    else:
        days = 7
    delivery_date_dt = input_date_dt + timedelta(days=days)
    return delivery_date_dt.strftime("%Y-%m-%d")

def get_cash_balance(as_of_date: Union[str, datetime]) -> float:
    """
    Cash = sales - stock purchases up to date.
    """
    try:
        if isinstance(as_of_date, datetime):
            as_of_date = as_of_date.isoformat()
        transactions = pd.read_sql(
            "SELECT * FROM transactions WHERE transaction_date <= :as_of_date",
            db_engine,
            params={"as_of_date": as_of_date},
        )
        if not transactions.empty:
            total_sales = transactions.loc[transactions["transaction_type"] == "sales", "price"].sum()
            total_purchases = transactions.loc[transactions["transaction_type"] == "stock_orders", "price"].sum()
            return float(total_sales - total_purchases)
        return 0.0
    except Exception as e:
        print(f"Error getting cash balance: {e}")
        return 0.0

def generate_financial_report(as_of_date: Union[str, datetime]) -> Dict:
    """
    Build a small financial snapshot as of date.
    """
    if isinstance(as_of_date, datetime):
        as_of_date = as_of_date.isoformat()
    cash = get_cash_balance(as_of_date)
    inventory_df = pd.read_sql("SELECT * FROM inventory", db_engine)
    inventory_value = 0.0
    inventory_summary = []
    for _, item in inventory_df.iterrows():
        stock_info = get_stock_level(item["item_name"], as_of_date)
        stock = stock_info["current_stock"].iloc[0]
        item_value = stock * item["unit_price"]
        inventory_value += item_value
        inventory_summary.append({
            "item_name": item["item_name"],
            "stock": stock,
            "unit_price": item["unit_price"],
            "value": item_value,
        })
    top_sales_query = """
        SELECT item_name, SUM(units) as total_units, SUM(price) as total_revenue
        FROM transactions
        WHERE transaction_type = 'sales' AND transaction_date <= :date
        GROUP BY item_name
        ORDER BY total_revenue DESC
        LIMIT 5
    """
    top_sales = pd.read_sql(top_sales_query, db_engine, params={"date": as_of_date})
    top_selling_products = top_sales.to_dict(orient="records")
    return {
        "as_of_date": as_of_date,
        "cash_balance": cash,
        "inventory_value": inventory_value,
        "total_assets": cash + inventory_value,
        "inventory_summary": inventory_summary,
        "top_selling_products": top_selling_products,
    }

def search_quote_history(search_terms: List[str], limit: int = 5) -> List[Dict]:
    """
    Historical quotes matching any of the search terms.
    """
    conditions = []
    params = {}
    for i, term in enumerate(search_terms):
        param_name = f"term_{i}"
        conditions.append(
            f"(LOWER(qr.response) LIKE :{param_name} OR "
            f"LOWER(q.quote_explanation) LIKE :{param_name})"
        )
        params[param_name] = f"%{term.lower()}%"
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    query = f"""
        SELECT
            qr.response AS original_request,
            q.total_amount,
            q.quote_explanation,
            q.job_type,
            q.order_size,
            q.event_type,
            q.order_date
        FROM quotes q
        JOIN quote_requests qr ON q.request_id = qr.id
        WHERE {where_clause}
        ORDER BY q.order_date DESC
        LIMIT {limit}
    """
    with db_engine.connect() as conn:
        result = conn.execute(text(query), params)
        return [dict(row) for row in result]

########################
########################
########################
# YOUR MULTI AGENT STARTS HERE
########################
########################
########################

# --- Tools for inventory agent ----------------------------------------------
def tool_check_stock(item_name: str, as_of: str) -> dict:
    """
    Return available stock for an item on a specific date (no side effects).
    """
    df = get_stock_level(item_name, as_of)
    available = 0
    if df is not None and not df.empty:
        for col in ("available_quantity", "current_stock", "quantity", "qty", "stock_level"):
            if col in df.columns:
                try:
                    available = int(df.iloc[0][col])
                    break
                except Exception:
                    pass
    return {"item": item_name, "as_of": as_of, "available": available}

# --- Tools for quoting agent --------------------------------------------------
def _median(nums):
    try:
        import statistics
        return statistics.median(nums) if nums else None
    except Exception:
        return None

def _history_unit_prices(item_name: str, limit: int = 50):
    try:
        rows = search_quote_history([item_name], limit=limit) or []
    except Exception:
        return []
    prices = []
    for r in rows:
        for k in ("unit_price", "unitPrice", "price_per_unit", "price"):
            if isinstance(r, dict) and k in r:
                try:
                    prices.append(float(r[k]))
                except Exception:
                    pass
                break
    return prices

def tool_basic_quote(item_name: str, quantity: int, as_of: str) -> dict:
    """
    Beginner-friendly pricing:
      - base unit = median(history) or $12.00 fallback
      - bulk discount: 3% (>=50), 5% (>=200)
    """
    prices = _history_unit_prices(item_name)
    base = _median(prices) or 12.00
    discount = 0.05 if quantity >= 200 else (0.03 if quantity >= 50 else 0.0)
    unit = round(base * (1.0 - discount), 2)
    total = round(unit * quantity, 2)
    rationale = (
        f"Base ${base:.2f} from {'history' if prices else 'fallback'}; "
        + (f"{int(discount*100)}% bulk discount applied." if discount else "no bulk discount.")
    )
    return {
        "status": "ok",
        "item_name": item_name,
        "as_of": as_of,
        "quantity": int(quantity),
        "unit_price": unit,
        "total_price": total,
        "rationale": rationale,
    }

# ---- Minimal Agents ----------------------------------------------------------
class InventoryAgent:
    """Read-only inventory checks and ETA."""
    def check(self, item_name: str, as_of: str) -> dict:
        return tool_check_stock(item_name, as_of)
    def eta(self, as_of: str, missing_qty: int) -> str | None:
        if missing_qty <= 0:
            return None
        return get_supplier_delivery_date(as_of, missing_qty)
    def reorder(self, item_name: str, quantity: int, unit_cost: float, date: str) -> int:
        """
        Place a supplier stock order (side effect). Returns transaction id.
        """
        # NOTE: price is interpreted as 'total price' by create_transaction.
        return create_transaction(
            item_name=item_name,
            transaction_type="stock_orders",
            quantity=int(quantity),
            price=float(unit_cost),  # keep simple per your current logic
            date=date,
        )

class QuotingAgent:
    """Simple quoting logic (uses history + bulk tiers)."""
    def quote(self, item_name: str, quantity: int, as_of: str) -> dict:
        return tool_basic_quote(item_name, quantity, as_of)

# ---- Orchestrator helper -----------------------------------------------------
def orchestrator_quote(item_name: str, quantity: int, as_of: str) -> dict:
    """
    Route a basic quote request: check stock, price, and ETA if needed.
    """
    inv = InventoryAgent()
    q = QuotingAgent()
    stock = inv.check(item_name, as_of)
    quote = q.quote(item_name, quantity, as_of)
    available = int(stock.get("available", 0))
    can_now = available >= int(quantity)
    eta = None if can_now else inv.eta(as_of, int(quantity) - available)
    return {
        "route": "quote",
        "item_name": item_name,
        "as_of": as_of,
        "requested_qty": int(quantity),
        "stock_available": available,
        "can_fulfill_immediately": bool(can_now),
        "eta_if_reorder": eta,
        "quote": quote,
    }

def orchestrator_reorder(item_name: str, quantity: int, unit_cost: float, as_of: str) -> dict:
    """
    Explicit restock: compute ETA, record a stock order, and report cash snapshot.
    """
    inv = InventoryAgent()
    eta = inv.eta(as_of, int(quantity))
    tx_id = inv.reorder(item_name, int(quantity), float(unit_cost), as_of)
    cash_now = float(get_cash_balance(as_of))
    return {
        "route": "reorder",
        "item_name": item_name,
        "as_of": as_of,
        "ordered_qty": int(quantity),
        "unit_cost": float(unit_cost),
        "eta": eta,
        "status": "stock_order_recorded",
        "transaction_id": tx_id,
        "cash_balance_as_of": cash_now,
    }

def _iso_from_mdy(mdy: str) -> str:
    return datetime.strptime(mdy, "%m/%d/%y").strftime("%Y-%m-%d")

def _canon_item(as_of: str, text: str) -> str | None:
    t = text.lower()
    try:
        inv = get_all_inventory(as_of) or {}
        names = list(inv.keys())
    except Exception:
        names = []
    found = [name for name in names if isinstance(name, str) and name.lower() in t]
    if found:
        return max(found, key=len)
    aliases = {
        "a4 paper": "A4 paper",
        "a3 paper": "A3 paper",
        "a4 glossy paper": "A4 glossy paper",
        "card stock": "cardstock",
        "cardstock": "cardstock",
    }
    for k, v in aliases.items():
        if k in t:
            return v
    m = re.search(r"\b([a-z0-9][a-z0-9\.\- ]*?(?:paper|cardstock))\b", t)
    if m:
        import re as _re
        phrase = _re.sub(r"^(quote|finalize|reorder)\s+\d+\s+", "", m.group(1)).strip()
        words = []
        for w in phrase.split():
            wl = w.lower()
            if wl in ("a4", "a3"):
                words.append(w.upper())
            else:
                words.append(w.capitalize())
        return " ".join(words)
    return None

def orchestrator_nl(request: str) -> dict:
    """
    Rule-based text router:
      - quote 120 A4 paper for 2025-08-25
      - finalize 20 A4 paper on 2025-08-25
      - reorder 100 A4 paper at 0.02 on 2025-08-25
    """
    text = request.strip().lower()
    as_of = None
    m_iso = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    m_mdy = re.search(r"\b(\d{1,2}/\d{1,2}/\d{2})\b", text)
    if m_iso:
        as_of = m_iso.group(1)
    elif m_mdy:
        try:
            as_of = _iso_from_mdy(m_mdy.group(1))
        except Exception:
            pass
    if not as_of:
        as_of = datetime.now().strftime("%Y-%m-%d")

    qty = None
    m_qty = re.search(r"\b(\d{1,6})\b", text)
    if m_qty:
        qty = int(m_qty.group(1))

    unit_cost = None
    m_cost = re.search(r"(?:at|\$)\s*([0-9]*\.?[0-9]+)", text)
    if m_cost:
        try:
            unit_cost = float(m_cost.group(1))
        except Exception:
            pass

    item = _canon_item(as_of, text)

    if text.startswith("quote") and item and qty:
        return orchestrator_quote(item, qty, as_of)
    if text.startswith("finalize") and item and qty:
        return orchestrator_finalize(item, qty, as_of)
    if text.startswith("reorder") and item and qty and unit_cost is not None:
        return orchestrator_reorder(item, qty, unit_cost, as_of)

    return {
        "status": "error",
        "message": "Try: 'quote 120 A4 paper for 2025-08-25' | "
                   "'finalize 20 A4 paper on 2025-08-25' | "
                   "'reorder 100 A4 paper at 0.02 on 2025-08-25'"
    }

def orchestrator_nl_llm(query: str) -> str:
    """
    LLM-backed natural-language interface using smolagents.
    Uses env: OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL.
    Exposes ONLY safe tools (no purchasing).
    Returns the agent's final string output.
    """
    try:
        from smolagents import CodeAgent, OpenAIServerModel, tool
    except Exception as e:
        return f"[error] smolagents not available: {e}"

    @tool
    def tool_quote_item(item_name: str, quantity: int, as_of: str) -> dict:
        """
        Return a quote summary.
        Args:
            item_name: Paper item name (e.g., "A4 paper", "cardstock").
            quantity: Number of sheets requested.
            as_of: ISO date 'YYYY-MM-DD' for the request context.
        """
        init_database(db_engine)
        return orchestrator_quote(item_name, int(quantity), as_of)

    @tool
    def tool_can_fulfill(item_name: str, quantity: int, as_of: str) -> dict:
        """
        Check availability (no purchases).
        Args:
            item_name: Paper item name.
            quantity: Number of sheets to check.
            as_of: ISO date 'YYYY-MM-DD'.
        """
        init_database(db_engine)
        s = orchestrator_quote(item_name, int(quantity), as_of)
        return {
            "available": int(s.get("stock_available", 0)),
            "can_fulfill": bool(s.get("can_fulfill_immediately")),
            "eta_if_reorder": s.get("eta_if_reorder"),
        }

    @tool
    def tool_get_supplier_delivery_date(start_date: str, quantity: int) -> str:
        """
        Estimate supplier ETA for a given quantity.
        Args:
            start_date: ISO date 'YYYY-MM-DD'.
            quantity: Quantity to order.
        """
        inv = InventoryAgent()
        return inv.eta(start_date, int(quantity))

    model = OpenAIServerModel(
    model_id=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    api_key=os.getenv("OPENAI_API_KEY", "")
    )

    system_prompt = (
        "You are the Orchestrator for Beaver's Choice Paper Co.\n"
        "Use ONLY these tools: tool_quote_item, tool_can_fulfill, tool_get_supplier_delivery_date.\n"
        "Do not place orders or record sales unless explicitly authorized.\n"
        "Extract any date and pass it as 'as_of' (YYYY-MM-DD).\n"
        "Return a concise JSON with: item, quantity, unit_price, total, "
        "can_ship_immediately, optional eta_if_reorder, rationale."
    )

    agent = CodeAgent(
    tools=[tool_quote_item, tool_can_fulfill, tool_get_supplier_delivery_date],
    model=model,
    instructions=system_prompt,   
    max_steps=6,
    verbosity_level=2,
    )
    return agent.run(query)

# ---- Sales / Order Agent -----------------------------------------------------
class SalesAgent:
    """Order fulfillment: record sales. No reorders here."""
    def record_sale(self, item_name: str, quantity: int, unit_price: float, date: str) -> int:
        return create_transaction(
            item_name=item_name,
            transaction_type="sales",
            quantity=int(quantity),
            price=float(unit_price),
            date=date,
        )

def orchestrator_finalize(item_name: str, quantity: int, as_of: str) -> dict:
    """
    Finalize an order if we have stock: record a sale at the quoted price.
    Otherwise, return ETA and do nothing.
    """
    summary = orchestrator_quote(item_name, quantity, as_of)
    if not summary.get("can_fulfill_immediately"):
        summary["status"] = "blocked_insufficient_stock"
        return summary
    unit_price = float(summary["quote"]["unit_price"])
    sales = SalesAgent()
    tx_id = sales.record_sale(item_name, int(quantity), unit_price, as_of)
    cash_now = float(get_cash_balance(as_of))
    summary.update({
        "status": "sale_recorded",
        "transaction_id": tx_id,
        "cash_balance_as_of": cash_now,
    })
    return summary

# Run your test scenarios by writing them here. Make sure to keep track of them.
def run_test_scenarios():
    print("Initializing Database...")
    init_database(db_engine)
    try:
        quote_requests_sample = pd.read_csv("quote_requests_sample.csv")
        quote_requests_sample["request_date"] = pd.to_datetime(
            quote_requests_sample["request_date"], format="%m/%d/%y", errors="coerce"
        )
        quote_requests_sample.dropna(subset=["request_date"], inplace=True)
        quote_requests_sample = quote_requests_sample.sort_values("request_date")
    except Exception as e:
        print(f"FATAL: Error loading test data: {e}")
        return

    # Get initial state
    initial_date = quote_requests_sample["request_date"].min().strftime("%Y-%m-%d")
    report = generate_financial_report(initial_date)
    current_cash = report["cash_balance"]
    current_inventory = report["inventory_value"]

    results = []
    for idx, row in quote_requests_sample.iterrows():
        request_date = row["request_date"].strftime("%Y-%m-%d")

        print(f"\n=== Request {idx+1} ===")
        print(f"Context: {row.get('job','')} organizing {row.get('event','')}")
        print(f"Request Date: {request_date}")
        print(f"Cash Balance: ${current_cash:.2f}")
        print(f"Inventory Value: ${current_inventory:.2f}")

        # Process request via NL (rule-based ensures no LLM dependency here)
        request_with_date = f"{row['request']} (Date of request: {request_date})"
        response = orchestrator_nl(request_with_date)

        # Update state
        report = generate_financial_report(request_date)
        current_cash = report["cash_balance"]
        current_inventory = report["inventory_value"]

        print(f"Response: {response}")
        print(f"Updated Cash: ${current_cash:.2f}")
        print(f"Updated Inventory: ${current_inventory:.2f}")

        results.append(
            {
                "request_id": idx + 1,
                "request_date": request_date,
                "cash_balance": current_cash,
                "inventory_value": current_inventory,
                "response": response,
            }
        )

        time.sleep(0.25)

    # Final report
    final_date = quote_requests_sample["request_date"].max().strftime("%Y-%m-%d")
    final_report = generate_financial_report(final_date)
    print("\n===== FINAL FINANCIAL REPORT =====")
    print(f"Final Cash: ${final_report['cash_balance']:.2f}")
    print(f"Final Inventory: ${final_report['inventory_value']:.2f}")

    pd.DataFrame(results).to_csv("test_results.csv", index=False)
    return results

if __name__ == "__main__":
    import sys

    # Ensure DB ready for any path
    init_database(db_engine)

    # debug env & versions
    if len(sys.argv) >= 2 and sys.argv[1] == "nl-debug":
        try:
            import smolagents
            ver = smolagents.__version__
        except Exception as e:
            ver = f"not available ({e})"
        print("=== NL DEBUG ===")
        print("smolagents version:", ver)
        print("OPENAI_API_KEY set?:", bool(os.getenv("OPENAI_API_KEY")))
        print("OPENAI_BASE_URL:", os.getenv("OPENAI_BASE_URL"))
        print("OPENAI_MODEL:", os.getenv("OPENAI_MODEL"))
        print("=== END NL DEBUG ===")
        sys.exit(0)

    # natural-language path (LLM if key present; else rule-based)
    if len(sys.argv) >= 2 and sys.argv[1] == "nl":
        query = " ".join(sys.argv[2:]).strip()
        if not query:
            print('Usage: python project_starter.py nl "quote 120 A4 paper for 2025-08-25"')
            sys.exit(1)
        if os.getenv("OPENAI_API_KEY"):
            print(orchestrator_nl_llm(query))
        else:
            print(json.dumps(orchestrator_nl(query), indent=2))
        sys.exit(0)

    # default: run scenarios
    run_test_scenarios()
