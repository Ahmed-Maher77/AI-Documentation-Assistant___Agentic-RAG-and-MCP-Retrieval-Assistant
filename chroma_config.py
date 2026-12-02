"""Shared Chroma location settings so ingestion, retrieval and MCP agree."""

import os
from pathlib import Path

# Imported at module load: a lazy first import inside an MCP stdio request
# handler stalls on Windows (numpy import never returns).
import chromadb

DEFAULT_COLLECTION_NAME = "langchain-docs-index"
DEFAULT_CHROMA_PATH = "./chroma_db"


def get_collection_name() -> str:
    return os.getenv("PINECONE_INDEX_NAME") or DEFAULT_COLLECTION_NAME


def get_chroma_path() -> str:
    return os.getenv("CHROMA_DB_PATH") or DEFAULT_CHROMA_PATH


def open_existing_collection():
    """Return the persisted collection, or None if no index exists.

    Has no side effects: nothing is created when the directory, database file
    or collection is missing.
    """
    if not (Path(get_chroma_path()) / "chroma.sqlite3").is_file():
        return None
    client = chromadb.PersistentClient(path=get_chroma_path())
    try:
        return client.get_collection(get_collection_name())
    except Exception:  # chromadb raises NotFoundError / ValueError by version
        return None


def missing_index_message() -> str:
    return (
        f"No indexed collection {get_collection_name()!r} found at "
        f"{get_chroma_path()!r}. Run ingestion.py first."
    )
