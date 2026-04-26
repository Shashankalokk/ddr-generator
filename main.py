# main.py
"""
DDR Report Generator — CrewAI Agentic Edition (Fixed)
======================================================
Multi-agent building diagnostic report system.

Works with LOCAL LLMs (ollama) AND cloud LLMs (gemini, deepseek).

Usage examples:

  # With Ollama (local, free, no API key needed):
  python main.py --inspection Inspection_report.pdf --thermal Thermal_report.pdf

  # With a specific local model:
  python main.py --inspection Inspection_report.pdf --thermal Thermal_report.pdf --llm ollama/llama3.2

  # With Gemini (free cloud):
  python main.py --inspection Inspection_report.pdf --thermal Thermal_report.pdf --llm gemini/gemini-2.0-flash --gemini-key YOUR_KEY

  # With DeepSeek:
  python main.py --inspection Inspection_report.pdf --thermal Thermal_report.pdf --llm deepseek/deepseek-chat --deepseek-key YOUR_KEY
"""

import argparse
import os
import sys

from pipeline_executor import run_pipeline


def main():
    parser = argparse.ArgumentParser(
        description="DDR Generator — Multi-agent building diagnostic report system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --inspection Inspection_report.pdf --thermal Thermal_report.pdf
  python main.py --inspection report.pdf --thermal thermal.pdf --llm ollama/llama3.2
  python main.py --inspection report.pdf --thermal thermal.pdf --llm gemini/gemini-2.0-flash --gemini-key YOUR_KEY
        """
    )
    parser.add_argument("--inspection", required=True,
                        help="Path to Inspection Report PDF")
    parser.add_argument("--thermal",    required=True,
                        help="Path to Thermal Report PDF")
    parser.add_argument("--output",     default="DDR_Report.pdf",
                        help="Output PDF path (default: DDR_Report.pdf)")
    parser.add_argument("--llm",        default="ollama/qwen3:4b",
                        help="LLM to use (default: ollama/llama3.1). "
                             "Examples: ollama/qwen3:4b, ollama/qwen2.5:3b, "
                             "gemini/gemini-2.0-flash, deepseek/deepseek-chat")
    parser.add_argument("--process",
                        choices=["sequential", "hierarchical"],
                        default="sequential",
                        help="CrewAI process type (default: sequential)")
    parser.add_argument("--gemini-key",   default=None,
                        help="Gemini API key (or set GEMINI_API_KEY env var)")
    parser.add_argument("--deepseek-key", default=None,
                        help="DeepSeek API key (or set DEEPSEEK_API_KEY env var)")
    parser.add_argument("--openai-key",   default=None,
                        help="OpenAI API key (or set OPENAI_API_KEY env var)")

    args = parser.parse_args()

    # ── Set API keys in environment ──────────────────────────────────
    if args.gemini_key:
        os.environ["GEMINI_API_KEY"] = args.gemini_key
    if args.deepseek_key:
        os.environ["DEEPSEEK_API_KEY"] = args.deepseek_key
    if args.openai_key:
        os.environ["OPENAI_API_KEY"] = args.openai_key

    # ── Validate LLM availability ────────────────────────────────────
    llm = args.llm
    if llm.startswith("gemini/") and not os.environ.get("GEMINI_API_KEY"):
        print("[ERROR] Gemini API key required for gemini/ models.")
        print("  Use --gemini-key YOUR_KEY or set GEMINI_API_KEY env var.")
        print("  Free key at: https://aistudio.google.com")
        sys.exit(1)

    if llm.startswith("deepseek/") and not os.environ.get("DEEPSEEK_API_KEY"):
        print("[ERROR] DeepSeek API key required for deepseek/ models.")
        print("  Use --deepseek-key YOUR_KEY or set DEEPSEEK_API_KEY env var.")
        sys.exit(1)

    if llm.startswith("ollama/"):
        print(f"[Info] Using local Ollama model: {llm}")
        print(f"[Info] Make sure Ollama is running: ollama serve")
        print(f"[Info] And model is pulled: ollama pull {llm.split('/')[1]}")

    # ── Run pipeline ─────────────────────────────────────────────────
    try:
        run_pipeline(
            inspection_pdf=args.inspection,
            thermal_pdf=args.thermal,
            output_pdf=args.output,
            llm=llm,
            process_type=args.process,
        )
    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
