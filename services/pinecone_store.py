"""Pinecone cloud vector store with local sentence-transformers embeddings."""

import json
import os
from typing import List, Dict, Any, Optional

import numpy as np
from pinecone import Pinecone

from config.logger import get_logger

logger = get_logger(__name__)

EMBEDDING_DIM = 384
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
MAX_METADATA_SIZE = 38000
MAX_FIELD_LENGTH = 500


class PineconeStore:
    """Cloud vector store backed by Pinecone, local sentence-transformers embeddings."""

    def __init__(self):
        self.api_key = os.getenv("PINECONE_API_KEY")
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "decisia-vectors")
        self.cloud = os.getenv("PINECONE_CLOUD", "aws")
        self.region = os.getenv("PINECONE_REGION", "us-east-1")

        if not self.api_key:
            raise ValueError("PINECONE_API_KEY not set in .env")

        self.pc = Pinecone(api_key=self.api_key)
        self._embedder = None
        self._index = None

    @property
    def embedder(self):
        """Lazy load sentence-transformers embedder."""
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer

            self._embedder = SentenceTransformer(EMBEDDING_MODEL)
            logger.info(f"Embedder loaded: {EMBEDDING_MODEL}")
        return self._embedder

    @property
    def index(self):
        """Lazy connect to Pinecone index."""
        if self._index is None:
            self._ensure_index()
            self._index = self.pc.Index(self.index_name)
        return self._index

    def _ensure_index(self):
        """Create serverless index if it doesn't exist."""
        existing = self.pc.list_indexes()

        if self.index_name in existing.names():
            logger.info(f"Index '{self.index_name}' already exists")
            return

        logger.info(f"Creating index '{self.index_name}'...")
        self.pc.create_index(
            name=self.index_name,
            dimension=EMBEDDING_DIM,
            metric="cosine",
            spec={
                "serverless": {
                    "cloud": self.cloud,
                    "region": self.region,
                }
            },
        )
        logger.info(f"Index '{self.index_name}' created")

    def embed_text(self, text: str) -> np.ndarray:
        """Generate embedding for text using local sentence-transformers."""
        emb = self.embedder.encode(text)
        norm = np.linalg.norm(emb)
        if norm > 0:
            emb = emb / norm
        return emb.astype(np.float32)

    def _row_to_text(self, row: Dict, table: str, columns: List[str]) -> str:
        """Convert SQL row to searchable text."""
        parts = [f"Table: {table}"]

        # Preferential column ordering for common DW tables to improve search relevance
        preferred_columns_map = {
            'FACT_SALES': ['Customer_ID', 'Sales Amount', 'Sales Amount (Actual)', 'Date', 'Posting Date', 'Region', 'Product_ID', 'Item No_'],
            'FACT_PURCHASE': ['Vendor_ID', 'Purchase_Amount', 'Date', 'Posting Date'],
            'FACT_CUSTOMER_PAYMENT_DETAIL': ['Customer No_', 'Amount', 'Posting Date', 'Document No_'],
            'CUSTOMER_DW': ['No_', 'Name', 'Region', 'City', 'Country'],
            'ITEM_DW': ['Item No_', 'Description', 'Category'],
            'CUSTOMER_LEDGER_ENTRY_DW': ['Customer No_', 'Entry No_', 'Posting Date', 'Document No_', 'Amount'],
        }

        key = table.upper()
        used = set()

        # Add preferred columns first
        for pref in preferred_columns_map.get(key, []):
            if pref in row and row[pref] is not None:
                val = str(row[pref]).strip()
                if val:
                    parts.append(f"{pref}: {val}")
                    used.add(pref)

        # Then add other provided columns (limit to avoid huge metadata)
        for col in columns:
            if col in used:
                continue
            if col in row and row[col] is not None:
                val = str(row[col]).strip()
                if val:
                    parts.append(f"{col}: {val}")
                    used.add(col)

        # Fallback: include any remaining key/values from row up to a limit
        if len(parts) < 2:
            for k, v in row.items():
                if k in used:
                    continue
                if v is None:
                    continue
                s = str(v).strip()
                if not s:
                    continue
                parts.append(f"{k}: {s}")
                used.add(k)
                if len(parts) >= 15:
                    break

        return " | ".join(parts)

    def upsert_table(
        self,
        table_name: str,
        rows: List[Dict],
        text_columns: Optional[List[str]] = None,
    ) -> int:
        """Embed rows locally and upsert to Pinecone with JSON metadata."""
        if not rows:
            return 0

        if text_columns is None:
            text_columns = [k for k in rows[0].keys() if rows[0].get(k) is not None]

        vectors = []
        for idx, row in enumerate(rows):
            text = self._row_to_text(row, table_name, text_columns)
            if not text.strip():
                continue

            vec = self.embed_text(text)

            metadata = {"table": table_name, "row_index": idx, "text": text}
            
            truncated_row = {}
            for col, val in row.items():
                if val is not None:
                    str_val = str(val)
                    if len(str_val) > MAX_FIELD_LENGTH:
                        str_val = str_val[:MAX_FIELD_LENGTH]
                    truncated_row[col] = str_val
            
            row_data = json.dumps(truncated_row, ensure_ascii=False)
            if len(row_data) > MAX_METADATA_SIZE:
                row_data = row_data[:MAX_METADATA_SIZE]
            
            metadata["row_data"] = row_data
            
            for col in text_columns[:10]:
                if col in truncated_row:
                    metadata[col] = truncated_row[col]

            vector_id = f"{table_name}_{idx}"
            vectors.append({"id": vector_id, "values": vec.tolist(), "metadata": metadata})

        if not vectors:
            return 0

        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i : i + batch_size]
            self.index.upsert(vectors=batch)

        logger.info(f"Upserted {len(vectors)} vectors for {table_name}")
        return len(vectors)

    def search(
        self, query: str, table_name: str, top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """Search within a specific table using metadata filter."""
        query_emb = self.embed_text(query)

        results = self.index.query(
            vector=query_emb.tolist(),
            top_k=top_k,
            filter={"table": {"$eq": table_name}},
            include_metadata=True,
            include_values=True,
        )

        return self._format_results(results)

    def search_all(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search across all tables (no filter)."""
        query_emb = self.embed_text(query)

        results = self.index.query(
            vector=query_emb.tolist(),
            top_k=top_k,
            include_metadata=True,
            include_values=True,
        )

        return self._format_results(results)

    def _format_results(self, query_result) -> List[Dict[str, Any]]:
        """Format Pinecone query results with full row_data."""
        formatted = []
        for match in query_result.get("matches", []):
            metadata = match.get("metadata", {})
            formatted.append(
                {
                    "score": match.get("score", 0.0),
                    "table": metadata.get("table", ""),
                    "text": metadata.get("text", ""),
                    "row_data": metadata.get("row_data", ""),
                    "metadata": {k: v for k, v in metadata.items() if k not in ["text", "row_data"]},
                }
            )
        return formatted

    def delete_table(self, table_name: str) -> int:
        """Delete all vectors for a table."""
        try:
            response = self.index.delete(filter={"table": {"$eq": table_name}})
            logger.info(f"Deleted vectors for {table_name}")
            return 1
        except Exception as e:
            logger.error(f"Failed to delete {table_name}: {e}")
            return 0

    def clear_all(self):
        """Delete all vectors from the index."""
        self.index.delete(delete_all=True)
        logger.info("Cleared all vectors from index")

    def get_stats(self) -> Dict[str, Any]:
        """Get index statistics."""
        status = self.index.describe_index_stats()
        return {
            "total_vectors": status.get("total_vector_count", 0),
            "index_name": self.index_name,
            "dimension": status.get("dimension", EMBEDDING_DIM),
        }


_global_pinecone_store: Optional[PineconeStore] = None


def get_pinecone_store() -> PineconeStore:
    """Get global PineconeStore singleton."""
    global _global_pinecone_store
    if _global_pinecone_store is None:
        _global_pinecone_store = PineconeStore()
    return _global_pinecone_store