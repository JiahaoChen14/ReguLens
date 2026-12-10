"""Run a bilingual ReguLens Stage 04 request and optionally save its full trace."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulens.agent import open_agent
from regulens.retrieval_data import write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--provider", choices=("ollama", "openai_compatible"))
    parser.add_argument("--trace", type=Path)
    args = parser.parse_args()
    with open_agent(provider=args.provider) as agent:
        result = agent.invoke(args.question)
    if args.trace:
        write_json(args.trace, result)
    print(result["answer"])
    print(f"status={result['status']} retriever_calls={result['retriever_calls']} llm_calls={result['llm_calls']}")
    return int(result["status"] == "error")


if __name__ == "__main__":
    raise SystemExit(main())
