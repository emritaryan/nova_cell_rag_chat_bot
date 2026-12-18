"""Interactive CLI (FR-18, FR-19).  Run:  python main.py   — type 'quit' to exit."""
from __future__ import annotations

import sys

from rag import MissingAPIKey, ask
from retriever import KnowledgeBaseEmpty


def main() -> int:
    print("Telecom Support Assistant (CLI). Type 'quit' to exit.\n")
    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not question:
            continue
        if question.lower() == "quit":
            return 0

        try:
            result = ask(question)
            print("Bot: ", end="", flush=True)
            for piece in result.iter_text():
                print(piece, end="", flush=True)
            print()
        except (MissingAPIKey, KnowledgeBaseEmpty) as e:
            print(f"\n[config error] {e}")
            return 1
        except Exception as e:
            print(f"\n[error] {type(e).__name__}: {e}")
            continue

        sources = sorted(result.hits, key=lambda h: h.score, reverse=True)
        label = "Sources" if result.grounded else "Closest matches (below relevance threshold)"
        print(f"  {label}: " + ", ".join(
            f"{h.doc.metadata.get('id')} ({h.score:.2f})" for h in sources[:5]))
        print()


if __name__ == "__main__":
    sys.exit(main())
