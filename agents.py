# agents.py
"""
Fixed agents.py — works with local LLMs (ollama/llama3.1, qwen, etc.)
AND cloud LLMs (gemini, deepseek, openai).

ROOT CAUSE OF ORIGINAL FAILURE:
  llama3.1 via ollama does NOT reliably execute tool calls — it describes
  them in text instead of calling them. This caused the entire pipeline to
  produce zero real output despite appearing to run.

THE FIX:
  Agents are used ONLY for LLM reasoning (text → JSON analysis).
  Tool execution (PDF extraction, file I/O, PDF rendering) is handled
  deterministically by pipeline_executor.py — guaranteed to run every time.
"""

from crewai import Agent


def build_agents(llm: str = "ollama/qwen3:4b") -> dict:

    inspection_analyst = Agent(
        role="Senior Building Inspection Analyst",
        goal=(
            "Read the provided inspection report text carefully and extract "
            "all findings into a precise, structured JSON document. "
            "Cover every area observed, every issue found, and every data gap."
        ),
        backstory=(
            "You are a senior structural inspector with 20 years of field experience. "
            "You read inspection reports with a sharp eye — you notice vague language, "
            "missing area descriptions, and photos that don't match written findings. "
            "You always output clean, structured JSON that junior staff can act on "
            "without needing the original document."
        ),
        llm=llm,
        verbose=True,
        max_iter=3,
        allow_delegation=False,
    )

    thermal_specialist = Agent(
        role="Thermal Imaging Specialist",
        goal=(
            "Read the provided thermal report text and extract all temperature "
            "anomalies, locations, and probable meanings into structured JSON."
        ),
        backstory=(
            "You hold a Level II thermography certification. You know a 4°C delta-T "
            "near a wall corner means moisture — not just cold air. You always note "
            "scan conditions and flag borderline or inconclusive readings."
        ),
        llm=llm,
        verbose=True,
        max_iter=3,
        allow_delegation=False,
    )

    diagnostic_lead = Agent(
        role="Chief Building Diagnostician",
        goal=(
            "Merge inspection and thermal findings into one unified DDR JSON. "
            "Eliminate duplicates, flag conflicts, assess severity with evidence, "
            "and write 'Not Available' for any gaps. Never invent facts."
        ),
        backstory=(
            "You are the lead diagnostician at a building consultancy with thousands "
            "of cases. You never pick a side when documents conflict — you flag it. "
            "Severity ratings are always backed by specific evidence, never gut feel."
        ),
        llm=llm,
        verbose=True,
        max_iter=4,
        allow_delegation=False,
    )

    report_writer = Agent(
        role="Technical Report Author",
        goal=(
            "Review the merged DDR JSON for completeness and clarity. Fix formatting, "
            "ensure all 7 sections exist, and return final clean JSON for PDF rendering."
        ),
        backstory=(
            "You have written 500+ DDR reports for architects and property managers. "
            "Clients want plain language: what's wrong, why, how bad, what to do. "
            "You verify every section is present and complete before signing off."
        ),
        llm=llm,
        verbose=True,
        max_iter=3,
        allow_delegation=False,
    )

    return {
        "inspection_analyst":  inspection_analyst,
        "thermal_specialist":  thermal_specialist,
        "diagnostic_lead":     diagnostic_lead,
        "report_writer":       report_writer,
    }
