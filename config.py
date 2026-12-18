"""Shared configuration: paths, model names, and the cached embedding model."""
from __future__ import annotations

import os
import threading
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
FAQ_PATH = DATA_DIR / "faq.csv"
TICKETS_DB = DATA_DIR / "tickets.db"
GUIDE_PDF = DATA_DIR / "telecom_guide.pdf"

CHROMA_DIR = ROOT / "chroma_store"
LOG_DIR = ROOT / "logs"
INTERACTION_LOG = LOG_DIR / "interactions.jsonl"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"   # FR-09
LLM_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")       # FR-13
LLM_TEMPERATURE = 0                                           # FR-12
LLM_REASONING_EFFORT = os.getenv("GROQ_REASONING_EFFORT", "none")

TOP_K = 3                     # FR-07: top-3 per collection
CHUNK_SIZE = 600              # FR-16
CHUNK_OVERLAP = 100           # FR-16

# Guardrail: if no retrieved document is at least this similar (cosine, 0..1),
# the question is treated as outside the knowledge base and the LLM is not called.
MIN_RELEVANCE = float(os.getenv("MIN_RELEVANCE", "0.30"))

# Collection names (FR-06). New sources: add an ingest_*.py and register in retriever.py.
FAQ_COLLECTION = "faq"
TICKETS_COLLECTION = "tickets"
GUIDES_COLLECTION = "guides"


# Streamlit sessions and the parallel retriever share these across threads, so first-time
# creation is locked (lru_cache alone does not stop two threads both creating one).
_lock = threading.RLock()


@lru_cache(maxsize=1)
def _load_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings

    def load(local_only: bool):
        return HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu", "local_files_only": local_only},
            encode_kwargs={"normalize_embeddings": True},
        )

    try:
        return load(local_only=True)     # cached: no network access at all
    except Exception:
        return load(local_only=False)    # first run: download (~90 MB)


def get_embeddings():
    """Local MiniLM embeddings (NFR-02). Loaded once per process."""
    with _lock:
        return _load_embeddings()


@lru_cache(maxsize=1)
def _create_client():
    import chromadb

    return chromadb.PersistentClient(
        path=str(CHROMA_DIR), settings=chromadb.Settings(anonymized_telemetry=False)
    )


def get_client():
    with _lock:
        return _create_client()


def get_store(collection: str):
    """Open (or create) a persisted Chroma collection using cosine distance.

    Looked up by name on each call, so a running app picks up a re-ingested collection.
    """
    from langchain_chroma import Chroma

    return Chroma(
        client=get_client(),
        collection_name=collection,
        embedding_function=get_embeddings(),
        collection_metadata={"hnsw:space": "cosine"},
    )


def reset_store(collection: str):
    """Drop and recreate a collection so ingest re-runs are idempotent (FR-17)."""
    get_store(collection).delete_collection()
    return get_store(collection)
