# services/sql_embedding_service.py
# SQL Server to Vector Embeddings Service
# Uses Pinecone for cloud storage, local sentence-transformers for embeddings

from typing import List, Dict, Any, Optional
from config.logger import get_logger

logger = get_logger(__name__)


def get_embedder():
    """Get embedder from PineconeStore."""
    return get_pinecone_store().embedder


def get_pinecone_store():
    """Get the global Pinecone store."""
    from services.pinecone_store import PineconeStore

    if not hasattr(get_pinecone_store, "_instance"):
        get_pinecone_store._instance = PineconeStore()
    return get_pinecone_store._instance


def extract_text_from_row(row: Dict[str, Any], table_name: str = "") -> str:
    """Convert a SQL row (dict) to searchable text."""
    if not row:
        return ""

    parts = []
    if table_name:
        parts.append(f"Table: {table_name}")

    for key, value in row.items():
        if value is not None and str(value).strip():
            parts.append(f"{key}: {value}")

    return " | ".join(parts)


def embed_sql_results(
    results: List[Dict[str, Any]],
    table_name: str,
    include_columns: Optional[List[str]] = None
) -> int:
    """Embed SQL query results using Pinecone."""
    ps = get_pinecone_store()
    return ps.upsert_table(table_name, results, include_columns)


def store_sql_embeddings(embeddings: List[Dict[str, Any]], index_name: str) -> None:
    """Store embeddings in Pinecone (compatibility wrapper)."""
    pass


def search_sql_embeddings(
    query: str,
    index_name: str,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """Search stored embeddings using Pinecone."""
    ps = get_pinecone_store()
    return ps.search(query, index_name, top_k)


def preload_table_embeddings(
    table_name: str,
    query_func,
    column_mapping: Optional[Dict[str, str]] = None
) -> int:
    """Preload embeddings from a database table."""
    ps = get_pinecone_store()
    return ps.upsert_table(table_name, query_func(), [c for c in (column_mapping or {}).keys()])


def clear_embeddings(index_name: Optional[str] = None) -> None:
    """Clear stored embeddings."""
    ps = get_pinecone_store()
    if index_name:
        ps.delete_table(index_name)
    else:
        ps.clear_all()


def get_embedding_stats() -> Dict[str, Any]:
    """Get statistics about stored embeddings."""
    ps = get_pinecone_store()
    return ps.get_stats()


def save_embeddings_to_file(index_name: str, filepath: str) -> bool:
    """Save embeddings to file (Pinecone handles persistence)."""
    return True


def load_embeddings_from_file(filepath: str, index_name: str) -> int:
    """Load embeddings from file (Pinecone cloud handles this)."""
    return 0