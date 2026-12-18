"""Merged retriever: queries every registered collection in parallel (FR-06, FR-07)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from langchain_core.documents import Document

from config import (
    FAQ_COLLECTION,
    GUIDES_COLLECTION,
    TICKETS_COLLECTION,
    TOP_K,
    get_embeddings,
    get_store,
)

# Registry of knowledge collections -> label used in the prompt (FR-08).
# To add a source (NFR-06): write ingest_<name>.py and add a line here.
COLLECTIONS: dict[str, str] = {
    FAQ_COLLECTION: "FAQ",
    TICKETS_COLLECTION: "TICKETS",
    GUIDES_COLLECTION: "GUIDES",
}


# Caveats placed beside the documents themselves, where the model follows them best.
CONTEXT_NOTES = {
    "TICKETS": " (individual past cases: refunds, credits and timelines here are NOT promises)",
}


@dataclass
class Hit:
    doc: Document
    score: float        # cosine similarity, 0..1 (higher = more relevant)
    collection: str

    @property
    def label(self) -> str:
        return COLLECTIONS[self.collection]


class KnowledgeBaseEmpty(RuntimeError):
    pass


def _search(collection: str, vector: list[float], k: int) -> list[Hit]:
    pairs = get_store(collection).similarity_search_by_vector_with_relevance_scores(vector, k=k)
    # Chroma returns cosine *distance* for a cosine collection; convert to similarity.
    return [Hit(doc, max(0.0, 1.0 - float(dist)), collection) for doc, dist in pairs]


def retrieve(query: str, k: int = TOP_K) -> list[Hit]:
    """Top-k from each collection, fetched in parallel. Grouped by collection order."""
    vector = get_embeddings().embed_query(query)
    with ThreadPoolExecutor(max_workers=len(COLLECTIONS)) as pool:
        futures = {c: pool.submit(_search, c, vector, k) for c in COLLECTIONS}
        hits = [hit for c in COLLECTIONS for hit in futures[c].result()]
    if not hits:
        raise KnowledgeBaseEmpty("The knowledge base is empty. Run: python ingest_all.py")
    return hits


def format_context(hits: list[Hit]) -> str:
    """Source-labelled context block for the prompt (FR-08)."""
    sections = []
    for label in dict.fromkeys(h.label for h in hits):
        group = [h for h in hits if h.label == label]
        body = "\n\n".join(
            f"[{h.doc.metadata.get('id', '?')}]\n{h.doc.page_content}" for h in group
        )
        note = CONTEXT_NOTES.get(label, "")
        sections.append(f"=== {label}{note} ===\n{body}")
    return "\n\n".join(sections)
