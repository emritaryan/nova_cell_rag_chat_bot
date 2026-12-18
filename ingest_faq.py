"""Load data/faq.csv into the `faq` collection (FR-14: 1 row = 1 document)."""
from __future__ import annotations

import csv

from langchain_core.documents import Document

from config import FAQ_COLLECTION, FAQ_PATH, reset_store


def load_faq_documents() -> list[Document]:
    docs = []
    with open(FAQ_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            docs.append(
                Document(
                    page_content=f"Q: {row['question'].strip()}\nA: {row['answer'].strip()}",
                    metadata={
                        "source": "FAQ",
                        "id": f"FAQ-{row['id']}",
                        "title": row["question"].strip(),
                        "category": row.get("category", ""),
                    },
                )
            )
    return docs


def ingest() -> int:
    docs = load_faq_documents()
    store = reset_store(FAQ_COLLECTION)
    store.add_documents(docs, ids=[d.metadata["id"] for d in docs])
    return len(docs)


if __name__ == "__main__":
    print(f"Ingested {ingest()} FAQ entries into '{FAQ_COLLECTION}'.")
