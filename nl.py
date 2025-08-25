# nl.py
"""
Usage:
  python nl.py "quote 120 A4 paper for 2025-08-25"
If OPENAI_API_KEY is set (e.g., via .env), uses smolagents LLM.
Otherwise falls back to local router (no network needed).
"""
from __future__ import annotations
import os, sys

# 1) Minimal .env loader (optional)
def load_env(path: str = ".env") -> None:
    try:
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                s = raw.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip(); v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass

def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: python nl.py "your request"')
        sys.exit(2)
    request = " ".join(sys.argv[1:])

    # ensure DB is initialized
    import project_starter as ps
    ps.init_database(ps.db_engine)

    load_env()
    api_key = os.getenv("OPENAI_API_KEY")
    try:
        from agents.smol_tools import tool_quote, tool_finalize, tool_restock
        from smolagents import CodeAgent
        try:
            # smolagents >= 1.21
            from smolagents import OpenAIServerModel
        except Exception:
            # older path fallback
            from smolagents.models import OpenAIServerModel
        have_smol = True
    except Exception:
        have_smol = False

    # 2) LLM path if possible
    if have_smol and api_key:
        try:
            model = OpenAIServerModel(
                model_id=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                api_base=os.getenv("OPENAI_BASE_URL", "https://openai.vocareum.com/v1"),
                api_key=api_key,
            )
            agent = CodeAgent(
                tools=[tool_quote, tool_finalize, tool_restock],
                model=model,
                max_steps=4,
            )
            instructions = (
                "You are the Orchestrator for Beaver's Choice Paper Co.\n"
                "Use ONLY these tools: tool_quote, tool_finalize, tool_restock.\n"
                "Dates must be passed exactly as provided (YYYY-MM-DD or convert MM/DD/YY to ISO).\n"
                "Never call tool_restock unless the user explicitly asks to reorder.\n"
                "Return a short customer-friendly answer (item, qty, price, availability/ETA, brief rationale).\n\n"
            )
            print(agent.run(instructions + request))
            return
        except Exception as e:
            print(f"[warn] LLM path unavailable ({e!r}). Falling back to local routing.")

    # 3) Offline/local fallback
    from project_starter import orchestrator_nl
    import json
    resp = orchestrator_nl(request)
    print(json.dumps(resp, indent=2))

if __name__ == "__main__":
    main()
