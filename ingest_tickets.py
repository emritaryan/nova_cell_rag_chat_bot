"""Load resolved tickets from data/tickets.db into the `tickets` collection (FR-15)."""
from __future__ import annotations

import sqlite3

from langchain_core.documents import Document

from config import TICKETS_COLLECTION, TICKETS_DB, reset_store


def load_ticket_documents() -> list[Document]:
    conn = sqlite3.connect(f"file:{TICKETS_DB.as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT ticket_id, category, issue_type, description, resolution "
            "FROM tickets WHERE status = 'resolved' ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    return [
        Document(
            page_content=(
                f"Issue: {issue_type}\n"
                f"Customer report: {description}\n"
                f"What the support agent did (internal, not customer steps): {resolution}"
            ),
            metadata={
                "source": "TICKET",
                "id": ticket_id,
                "title": issue_type,
                "category": category,
            },
        )
        for ticket_id, category, issue_type, description, resolution in rows
    ]


def ingest() -> int:
    docs = load_ticket_documents()
    store = reset_store(TICKETS_COLLECTION)
    if docs:
        store.add_documents(docs, ids=[d.metadata["id"] for d in docs])
    return len(docs)


if __name__ == "__main__":
    print(f"Ingested {ingest()} resolved tickets into '{TICKETS_COLLECTION}'.")
