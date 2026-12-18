"""Rebuild every knowledge collection. Safe to re-run (each collection is reset first)."""
import ingest_faq
import ingest_guides
import ingest_tickets

if __name__ == "__main__":
    print(f"faq:     {ingest_faq.ingest()} documents")
    print(f"tickets: {ingest_tickets.ingest()} documents")
    print(f"guides:  {ingest_guides.ingest()} documents")
    print("Done. Vector store persisted to chroma_store/.")
