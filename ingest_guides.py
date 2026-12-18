"""Chunk data/telecom_guide.pdf into the `guides` collection (FR-16: 600 chars, 100 overlap)."""
from __future__ import annotations

import re

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from config import CHUNK_OVERLAP, CHUNK_SIZE, GUIDE_PDF, GUIDES_COLLECTION, reset_store


def load_guide_documents() -> list[Document]:
    reader = PdfReader(str(GUIDE_PDF))
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    docs: list[Document] = []
    for page_no, page in enumerate(reader.pages, start=1):
        text = re.sub(r"[ \t]+", " ", page.extract_text() or "").strip()
        if not text:
            continue
        for i, chunk in enumerate(splitter.split_text(text), start=1):
            docs.append(
                Document(
                    page_content=chunk,
                    metadata={
                        "source": "GUIDE",
                        "id": f"GUIDE-p{page_no}-c{i}",
                        "title": f"{GUIDE_PDF.name}, page {page_no}",
                        "page": page_no,
                    },
                )
            )
    return docs


def ingest() -> int:
    docs = load_guide_documents()
    store = reset_store(GUIDES_COLLECTION)
    if docs:
        store.add_documents(docs, ids=[d.metadata["id"] for d in docs])
    return len(docs)


if __name__ == "__main__":
    print(f"Ingested {ingest()} guide chunks into '{GUIDES_COLLECTION}'.")
