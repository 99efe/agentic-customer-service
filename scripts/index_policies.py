"""Rebuild only when policy files or embedding model change."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from supportlab.rag import documents
from supportlab.vectors import MODEL, DIM, build

if __name__ == "__main__":
    docs = documents()
    build(docs)
    print(f"{len(docs)} belge · {MODEL} · {DIM} boyut · sqlite-vec")
