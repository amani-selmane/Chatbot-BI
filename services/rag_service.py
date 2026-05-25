"""RAG (Retrieval Augmented Generation) service for KPI and business definitions."""

import os
import re
from typing import List, Dict, Any, Tuple, Optional
import numpy as np

from config.logger import get_logger

logger = get_logger(__name__)


class SimpleVectorStore:
    """Lightweight in-memory vector store with cosine similarity."""

    def __init__(self) -> None:
        self.documents: List[str] = []
        self.embeddings: List[np.ndarray] = []
        self.metadata: List[Dict[str, Any]] = []

    def add_document(
        self, text: str, embedding: np.ndarray, metadata: Dict[str, Any] = None
    ) -> None:
        """Add document with embedding."""
        self.documents.append(text)
        self.embeddings.append(embedding)
        self.metadata.append(metadata or {})

    def search(self, query_embedding: np.ndarray, top_k: int = 3) -> List[Tuple[str, float]]:
        """Search for top-k similar documents."""
        if not self.embeddings:
            return []

        similarities = []
        for emb in self.embeddings:
            sim = self._cosine_similarity(query_embedding, emb)
            similarities.append(sim)

        top_indices = np.argsort(similarities)[-top_k:][::-1]
        return [
            (self.documents[i], float(similarities[i]))
            for i in top_indices
            if similarities[i] > 0.3
        ]

    @staticmethod
    def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity."""
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a, b) / (norm_a * norm_b))


class RAGService:
    """Retrieval Augmented Generation for business context."""

    def __init__(self, doc_dir: str = "rag_documents") -> None:
        self.doc_dir = doc_dir
        self.vector_store = SimpleVectorStore()
        self.local_vector_store = SimpleVectorStore()
        self.embedder = None
        self._initialized = False

    def initialize(self) -> None:
        """Load documents and embeddings."""
        try:
            from sentence_transformers import SentenceTransformer
            self.embedder = SentenceTransformer("all-MiniLM-L6-v2")
        except ImportError:
            logger.warning("sentence-transformers not installed. RAG disabled.")
            return

        self.load_documents()
        self._initialized = True

    def load_documents(self) -> None:
        """Load documents from disk."""
        if not os.path.exists(self.doc_dir):
            os.makedirs(self.doc_dir)
            self._create_default_documents()

        for filename in os.listdir(self.doc_dir):
            if filename.endswith(".txt"):
                filepath = os.path.join(self.doc_dir, filename)
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        content = f.read()
                        chunks = self._chunk_text(content, chunk_size=300)
                        self.embed_documents(chunks, source=filename)
                        self.embed_local_documents(chunks, source=filename)
                    logger.info(f"Loaded {len(chunks)} chunks from {filename}")
                except Exception as e:
                    logger.error(f"Failed to load {filename}: {e}")

    def embed_documents(self, documents: List[str], source: str = "local") -> None:
        """Embed documents and store vectors."""
        if not self.embedder:
            return

        for doc in documents:
            if not doc.strip():
                continue
            emb = self.embedder.encode(doc)
            self.vector_store.add_document(doc, np.array(emb), {"source": source})

    def embed_local_documents(self, documents: List[str], source: str = "local") -> None:
        """Embed documents for local fast search."""
        if not self.embedder:
            return

        for doc in documents:
            if not doc.strip():
                continue
            emb = self.embedder.encode(doc)
            self.local_vector_store.add_document(doc, np.array(emb), {"source": source})

    VAGUE_BI_PATTERNS = [
        "analyse bi", "analyse complète", "faire une analyse",
        "bi", "kpi", "indicateurs", "tableau de bord",
        "performance", "chiffres", "bilan", "synthèse",
    ]
    BI_EXPANSION = " ventes montant client chiffre affaires quantité revenue"

    SCHEMA_PATTERNS = [
        "quelle table", "quelles tables", "table disponible",
        "what tables", "available table",
        "autres tables", "other tables",
        "que contient", "liste des tables",
        "schéma", "tables disponibles",
        "donne moi la liste", "list of tables",
    ]
    CATALOG_QUERIES = [
        "données", "ventes", "client", "produit",
        "stock", "fournisseur", "achat", "facture",
        "écriture", "mouvement", "paie", "compta",
    ]

    def _expand_bi_query(self, query: str) -> str:
        """Expand vague BI queries with KPI keywords for better fact table retrieval."""
        lower = query.lower()
        for pattern in self.VAGUE_BI_PATTERNS:
            if pattern in lower:
                return query + self.BI_EXPANSION
        return query

    def _search_local_documents(self, query: str, top_k: int = 3):
        """Search local KPI and business docs for definitional questions."""
        if not self.embedder or not self.local_vector_store.embeddings:
            return []

        embedding = self.embedder.encode(query)
        return self.local_vector_store.search(np.array(embedding), top_k=top_k)

    def _format_local_results(self, results) -> str:
        """Format local documentation results into concise context."""
        lines = []
        for idx, (doc, score) in enumerate(results, start=1):
            lines.append(f"**Source {idx}, score {score:.2f}**")
            for line in doc.splitlines():
                text = line.strip()
                if not text:
                    continue
                lines.append(text)
                if len(lines) >= 12:
                    break
            lines.append("")
        return "\n".join(lines).strip()

    def _is_schema_question(self, query: str) -> bool:
        """Detect if user is asking about available tables / schema."""
        lower = query.lower()
        return any(p in lower for p in self.SCHEMA_PATTERNS)

    def _discover_table_catalog(self) -> str:
        """Return database table list using metadata rather than Pinecone."""
        try:
            from data.db_connection import get_database_tables
            tables = get_database_tables()
            if not tables:
                return "Aucune table disponible ou le schéma n'a pas pu être récupéré."

            lines = ["## 📚 Tables disponibles dans la base de données\n"]
            lines.append("| Table |")
            lines.append("|-------|")
            for table in tables:
                lines.append(f"| {table} |")
            lines.append("")
            lines.append(f"*{len(tables)} tables listées*")
            lines.append("Posez une question sur une table ou une mesure spécifique pour obtenir des détails métiers.")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"Schema discovery failed: {e}")
            return "Impossible de récupérer le schéma de la base de données."

    def format_context(self, results: List[Dict[str, Any]]) -> str:
        """Format Pinecone results as readable context for the LLM."""
        from services.prompt_template import format_context_table
        return format_context_table(results)

    def retrieve_context(self, query: str, top_k: int = 5, raw: bool = False):
        """Retrieve relevant context for a query using Pinecone."""
        if self._is_schema_question(query):
            return self._discover_table_catalog()

        if self.is_definitional_question(query):
            local_results = self._search_local_documents(query, top_k=3)
            if local_results:
                return self._format_local_results(local_results)

        try:
            expanded = self._expand_bi_query(query)
            from services.pinecone_store import get_pinecone_store

            ps = get_pinecone_store()
            results = ps.search_all(expanded, top_k=top_k)

            if not results:
                return [] if raw else ""

            if raw:
                return results

            return self.format_context(results)
        except Exception as e:
            logger.error(f"RAG retrieval failed: {e}")
            return ""

    def is_definitional_question(self, question: str) -> bool:
        """Detect if question asks for definitions/KPI explanations in French or English."""
        keywords = [
            # English
            "what is", "define", "meaning of", "kpi", "metric", "how to calculate", "explain",
            "how is calculated", "what does", "formula",
            # French - Définition & Explication
            "qu'est-ce que", "c'est quoi", "définition", "définir", "explique", 
            "comment calculer", "métrique", "kpi", "quelle est la formule",
            "à quoi correspond", "signification de", "quel est le calcul", "comment on calcule",
            "comment se calcule", "calcul de", "formule de", "comment déterminer"
        ]
        lower_q = question.lower()
        return any(kw in lower_q for kw in keywords)

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 300) -> List[str]:
        """Split text into chunks."""
        words = text.split()
        chunks = []
        for i in range(0, len(words), chunk_size):
            chunk = " ".join(words[i : i + chunk_size])
            chunks.append(chunk)
        return chunks

    @staticmethod
    def _create_default_documents() -> None:
        """Create sample KPI documentation."""
        docs = {
            "kpi_definitions.txt": """
CA (Chiffre d'Affaires) - Total revenue in currency units.
Calculated as: SUM of all sales transactions.

Top Clients - Customers ranked by total sales amount in descending order.
Used for: Identifying key business drivers and concentration risk.

Montant par mois - Monthly aggregation of revenue.
Used for: Trend analysis and seasonal detection.

Clients en retard - Overdue customers with outstanding payments.
Calculated as: WHERE payment_date > due_date AND status != 'paid'.

CA Variation - Year-over-year revenue comparison.
Formula: (Current Year CA - Prior Year CA) / Prior Year CA * 100.
Positive: Growth. Negative: Decline.
            """,
            "business_rules.txt": """
Customer Ledger Entry - Core transaction record for customer interactions.
Fields: Entry No_, Posting Date, Document No_, Amount.

Sales Amount Actual - Actual revenue recognized (vs budgeted).
Classification: Revenue dimension.

Detailed Customer Ledger Entries - Granular transaction records for audit and reconciliation.
Related to: Customer_view and core ledger tables.

Vendor Ledger Entry - Supplier transaction record.
Fields: Entry No_, Posting Date, Credit/Debit Amount.

Global Dimension 1 & 2 - Organizational hierarchy dimensions.
Used for: Multi-level P&L analysis.
            """,
        }

        rag_dir = "rag_documents"
        os.makedirs(rag_dir, exist_ok=True)
        for filename, content in docs.items():
            filepath = os.path.join(rag_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            logger.info(f"Created default document: {filename}")


_global_rag_service = RAGService()


def get_rag_service() -> RAGService:
    """Get global RAG service singleton."""
    if not _global_rag_service._initialized:
        _global_rag_service.initialize()
    return _global_rag_service


def register_sql_embeddings(
    sql_results: List[Dict[str, Any]],
    table_name: str,
    include_columns: Optional[List[str]] = None
) -> int:
    """
    Register SQL query results as embeddings for semantic search.
    
    Args:
        sql_results: List of row dictionaries from SQL query
        table_name: Name of the source table
        include_columns: Only embed these columns (None = all)
    
    Returns:
        Number of embeddings stored
    """
    from services.pinecone_store import get_pinecone_store
    
    ps = get_pinecone_store()
    return ps.upsert_table(table_name, sql_results, include_columns)


def search_sql_context(query: str, table_name: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """
    Search SQL embeddings for a query.
    
    Args:
        query: Search query
        table_name: Which SQL table to search
        top_k: Number of results
    
    Returns:
        List of matching results with scores
    """
    from services.pinecone_store import get_pinecone_store
    
    ps = get_pinecone_store()
    return ps.search(query, table_name, top_k)
