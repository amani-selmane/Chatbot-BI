# api/routes/chat.py
# This module defines the chat route for the FastAPI application.
# Uses Pinecone for retrieval (no SQL) - new flow after refactoring

import json
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from api.schemas.chat_schema import (
    ChatRequest,
    ChatResponse,
    SessionResponse,
    SessionRenameRequest,
    SessionInfo,
    SessionsResponse,
    SessionDetailResponse,
    AnalyticsResponse,
)
from services.memory_service import get_memory_service
from services.pinecone_store import get_pinecone_store
from services.rag_service import get_rag_service
from services.analytics_service import get_analytics_service
from data.db_connection import get_database_schema, get_database_tables, get_db_connection, execute_query
from services.cache_service import get_cache_service
from services.bi_assistant import get_bi_assistant
from services.sentiment_service import get_sentiment_service
from config.logger import get_logger
from config.settings import settings

logger = get_logger(__name__)
router = APIRouter()

# Initialize services
cache_service = get_cache_service(
    ttl_seconds=settings.CACHE_TTL_SECONDS,
    max_size=settings.CACHE_MAX_SIZE
)
memory_service = get_memory_service()
rag_service = get_rag_service()
analytics_service = get_analytics_service()
bi_assistant = get_bi_assistant()
sentiment_service = get_sentiment_service()


def _format_sql_insight(rows: List[Dict], question: str) -> str:
    """Format SQL aggregation results as a BI dashboard table."""
    if not rows:
        return "Aucune donnée trouvée pour cette requête."

    cols = list(rows[0].keys())
    header = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join(["---"] * len(cols)) + "|"
    row_lines = []
    for row in rows[:25]:
        cells = []
        for col in cols:
            val = row.get(col, "")
            if isinstance(val, float):
                cells.append(f"{val:,.0f}")
            elif val is None:
                cells.append("-")
            else:
                s = str(val)
                cells.append(s[:50] if len(s) > 50 else s)
        row_lines.append("| " + " | ".join(cells) + " |")

    table = "\n".join([header, sep] + row_lines)
    total = len(rows)
    shown = min(25, total)

    return (
        f"## 📊 Résultats — {question[:70]}\n\n"
        f"📋 **Données ({shown} lignes affichées)**\n\n"
        f"{table}\n\n"
        f"📈 **Analyse**\n\n"
        f"{total} enregistrement(s) trouvé(s) dans le datawarehouse."
    )


def _extract_chart_data(query: str, results: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """Extract structured chart data from Pinecone search results."""
    try:
        if results is None:
            from services.pinecone_store import get_pinecone_store
            ps = get_pinecone_store()
            results = ps.search_all(query, top_k=10)

        labels, values = [], []
        for r in results:
            row_data = r.get("row_data", "")
            if not row_data:
                continue
            data = json.loads(row_data)
            text_col = next((k for k, v in data.items() if isinstance(v, str) and v.strip()), None)
            num_col = next((k for k, v in data.items() if isinstance(v, (int, float))), None)
            if text_col and num_col is not None:
                labels.append(str(data[text_col])[:30])
                values.append(float(data[num_col]))

        if labels and values:
            return {"labels": labels, "values": values, "type": "bar"}
    except Exception:
        pass
    return None


@router.post("/session", response_model=SessionResponse)
async def create_session():
    """Create a new conversation session."""
    session_id = memory_service.create_session()
    return SessionResponse(session_id=session_id)


@router.get("/sessions", response_model=SessionsResponse)
async def list_sessions():
    """Return all saved sessions with metadata."""
    sessions = memory_service.list_sessions()
    return SessionsResponse(sessions=sessions, count=len(sessions))


@router.post("/sessions/{session_id}/rename", response_model=SessionInfo)
async def rename_session(session_id: str, request: SessionRenameRequest):
    """Rename a saved session."""
    if not request.new_name or not request.new_name.strip():
        raise HTTPException(status_code=400, detail="Session name cannot be empty")

    success = memory_service.rename_session(session_id, request.new_name)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")

    return SessionInfo(
        session_id=session_id,
        session_name=memory_service.get_session_name(session_id),
        interaction_count=len(memory_service.get_session_interactions(session_id)),
        created_at=None,
        updated_at=None,
        last_timestamp=None,
        last_question=None,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Endpoint to handle user chat requests for BI queries.
    Processes the question: checks cache, generates SQL, executes it, generates insights, and returns the response.
    """
    start_time = time.time()
    success = False

    try:
        model_name = settings.OLLAMA_MODEL
        session_id = request.session_id or memory_service.create_session()
        cache_key = f"simple-v1::{model_name}::{request.question.strip()}"

        # Retrieve conversation history early (needed for cache hit insights too)
        conversation_history = memory_service.get_session_interactions(session_id)

        # Step 0: Check cache first
        cached_response = cache_service.get(cache_key)
        if cached_response:
            logger.warning(f"Cache HIT for question: {request.question[:50]}...")
            elapsed = time.time() - start_time
            analytics_service.record_query(
                question=request.question,
                response_time=elapsed,
                success=True,
                cache_hit=True,
                model=settings.GROQ_MODEL,
            )
            return cached_response

        logger.warning(f"Cache MISS - Processing model={model_name}, question: {request.question[:50]}...")

        # Step 0.5: Handle schema questions first for better table list responses
        if rag_service._is_schema_question(request.question):
            schema_text = rag_service.retrieve_context(request.question)
            if not schema_text:
                schema_text = "Aucune table disponible ou impossible de lire le schéma."

            response = ChatResponse(
                sql_query=None,
                data={"type": "schema_result", "schema": schema_text},
                insight=schema_text,
                deterministic_insight=schema_text,
                rag_context=schema_text,
                session_id=session_id,
            )
            cache_service.set(cache_key, response)
            memory_service.add_interaction(
                session_id,
                request.question,
                "SCHEMA_QUERY",
                {"type": "schema_result", "schema": schema_text},
                schema_text,
            )
            elapsed = time.time() - start_time
            analytics_service.record_query(
                question=request.question,
                response_time=elapsed,
                success=True,
                cache_hit=False,
                model="SCHEMA_SERVICE",
            )
            return response

        # Step 0.5: Retrieve RAG context for ALL questions (not just definitional)
        # RAG provides business context that helps SQL generation & interpretation
        rag_context = rag_service.retrieve_context(request.question)
        if rag_context:
            logger.info("RAG context retrieved for business intelligence context")

        # Step 0.6: Retrieve conversation context
        is_followup = memory_service.detect_followup(request.question, session_id)
        conv_context = ""
        reformulated_question = request.question  # Default: use original question
        
        if is_followup and conversation_history:
            from services.llm_service import inject_conversation_context, reformulate_question_with_context
            
            # Try to reformulate ambiguous short questions using previous context
            last_question = conversation_history[-1].get("question", "")
            if last_question and len(request.question.split()) <= 3:  # Very short question
                reformulated_question = reformulate_question_with_context(request.question, last_question)
                logger.warning(f"Reformulated '{request.question}' â†’ '{reformulated_question}'")
            
            conv_context = inject_conversation_context(
                reformulated_question,  # Use reformulated question
                conversation_history
            )
        
        # Step 0.7: Normalize question for clarity (improves SQL generation)
        from services.llm_service import rewrite_question_for_clarity
        normalized_question = rewrite_question_for_clarity(reformulated_question)
        if normalized_question != reformulated_question:
            logger.warning(f"Normalized question: '{reformulated_question}' â†’ '{normalized_question}'")
            reformulated_question = normalized_question

        # Step 0.8: Check if this is a sentiment analysis question
        logger.warning(f"Checking sentiment for: '{reformulated_question}' (original: '{request.question}')")
        if sentiment_service.is_sentiment_question(reformulated_question):
            logger.warning(f"Detected sentiment question: {reformulated_question[:50]}...")
            sentiment_answer = sentiment_service.answer_sentiment_question(reformulated_question)
            
            # Create sentiment-specific response
            response = ChatResponse(
                sql_query=None,  # Sentiment queries don't generate SQL
                data={"type": "sentiment_result", "answer": sentiment_answer},
                insight=sentiment_answer,
                deterministic_insight=sentiment_answer,
                rag_context=None,
                session_id=session_id,
            )
            
            # Cache the sentiment response
            cache_service.set(cache_key, response)
            
            # Add to memory
            memory_service.add_interaction(
                session_id, 
                request.question, 
                "SENTIMENT_QUERY", 
                [{"type": "sentiment_result", "answer": sentiment_answer}],  # Pass as list
                sentiment_answer
            )
            
            elapsed = time.time() - start_time
            logger.warning(f"Sentiment query completed in {elapsed:.2f}s")
            
            # Record analytics
            analytics_service.record_query(
                question=request.question,
                response_time=elapsed,
                success=True,
                cache_hit=False,
                model="SENTIMENT_SERVICE",
            )
            
            return response

        # Step 0.9: Check if this is a BI (Business Intelligence) question
        if bi_assistant.is_bi_question(request.question):
            logger.warning(f"Detected BI question: {request.question[:50]}...")
            from starlette.concurrency import run_in_threadpool
            bi_response, bi_link = await run_in_threadpool(bi_assistant.process_bi_question, request.question)
            
            # Create BI-specific response
            response = ChatResponse(
                sql_query=None,  # BI queries don't generate SQL
                data={"type": "bi_result", "kpi_result": bi_response, "dashboard_link": bi_link},
                insight=f"{bi_response}\nDashboard: {bi_link}",
                deterministic_insight=bi_response,
                rag_context=None,
                session_id=session_id,
            )
            
            # Cache the BI response
            cache_service.set(cache_key, response)
            
            # Add to memory
            memory_service.add_interaction(
                session_id, 
                request.question, 
                "BI_QUERY", 
                {"kpi": bi_response, "link": bi_link}, 
                bi_response
            )
            
            elapsed = time.time() - start_time
            logger.warning(f"BI query completed in {elapsed:.2f}s")
            
            # Record analytics
            analytics_service.record_query(
                question=request.question,
                response_time=elapsed,
                success=True,
                cache_hit=False,
                model="BI_ASSISTANT",
            )
            
            return response

        # Step 1 pre-check: SQL aggregation path (top clients, CA par mois, etc.)
        from services.fallback_sql_templates import generate_fallback_sql
        agg_sql = generate_fallback_sql(request.question)
        if agg_sql:
            try:
                from starlette.concurrency import run_in_threadpool as _rtp
                from data.db_connection import execute_query as _eq
                agg_data = await _rtp(_eq, agg_sql)
                if agg_data:
                    insight = _format_sql_insight(agg_data, request.question)
                    response = ChatResponse(
                        sql_query=agg_sql,
                        data={"type": "sql_result", "rows": agg_data[:50]},
                        insight=insight,
                        deterministic_insight=insight,
                        rag_context=None,
                        session_id=session_id,
                    )
                    cache_service.set(cache_key, response)
                    memory_service.add_interaction(session_id, request.question, "SQL_QUERY", agg_data[:3], insight)
                    elapsed = time.time() - start_time
                    logger.warning(f"SQL aggregation path OK in {elapsed:.2f}s")
                    analytics_service.record_query(question=request.question, response_time=elapsed, success=True, cache_hit=False, model="SQL_TEMPLATE")
                    return response
            except Exception as _e:
                logger.warning(f"SQL aggregation path failed: {_e}, falling through to Pinecone")

        # NEW FLOW: Pinecone-first retrieval (no SQL)
        # Step 1: Search Pinecone for context with a smaller result set for speed
        raw_context = rag_service.retrieve_context(request.question, top_k=3, raw=True)
        pinecone_results = raw_context
        
        if isinstance(raw_context, list):
            pinecone_results = rag_service.format_context(raw_context)
            chart_data = _extract_chart_data(request.question, results=raw_context)
        else:
            chart_data = _extract_chart_data(request.question)

        if not pinecone_results:
            # No relevant context found - return error message
            response = ChatResponse(
                sql_query=None,
                data={"type": "no_data", "answer": "Je n'ai pas trouvé cette information dans la base de données."},
                insight="Je n'ai pas trouvé cette information dans la base de données.",
                deterministic_insight="Je n'ai pas trouvé cette information dans la base de données.",
                rag_context=None,
                session_id=session_id,
            )
            cache_service.set(cache_key, response)
            memory_service.add_interaction(
                session_id, 
                request.question, 
                "PINECONE_NO_RESULT", 
                [],
                "Je n'ai pas trouvé cette information dans la base de données."
            )
            
            elapsed = time.time() - start_time
            logger.warning(f"Pinecone search returned no results in {elapsed:.2f}s")
            return response

        # Step 2: Generate response from Pinecone context using LLM
        from services.prompt_template import build_prompt
        from services.model_router import generate_response
        
        prompt = build_prompt(request.question, pinecone_results)

        # Generate quick summary from Pinecone context (no background LLM thread to avoid 429)
        from services.prompt_template import quick_summary_from_context
        insight = quick_summary_from_context(pinecone_results, request.question)

        # Try synchronous Groq enrichment with short timeout only if Groq is available
        if settings.GROQ_API_KEY and pinecone_results:
            try:
                enriched = generate_response(prompt, model_name=settings.GROQ_MODEL, timeout=8, use_fallback=False)
                if enriched:
                    insight = enriched
            except Exception:
                pass  # keep quick_summary fallback

        # Ensure insight is never None
        if not insight:
            insight = "Je n'ai pas pu générer une réponse à partir du contexte trouvé."

        # Extract chart data from retrieved Pinecone results without an extra search
        chart_data = _extract_chart_data(request.question, results=pinecone_results)

        # Step 3: Create response
        response = ChatResponse(
            sql_query=None,
            data={"type": "pinecone_result", "context": pinecone_results, "chart_data": chart_data},
            insight=insight,
            deterministic_insight=None,
            rag_context=pinecone_results,
            session_id=session_id,
            chart_data=chart_data,
        )

        # Step 4: Cache the response
        cache_service.set(cache_key, response)

        # Step 5: Add to memory
        memory_service.add_interaction(
            session_id, 
            request.question, 
            "PINECONE_QUERY", 
            [],
            insight
        )

        elapsed = time.time() - start_time
        logger.warning(f"Chat request completed in {elapsed:.2f}s")

        # Step 6: Record analytics
        analytics_service.record_query(
            question=request.question,
            response_time=elapsed,
            success=True,
            cache_hit=False,
            model="llama-3.3-70b-versatile",
        )

        # Step 7: Return response
        return response

    except ValueError as e:
        logger.warning("Pinecone retrieval error: %s", str(e), exc_info=True)
        elapsed = time.time() - start_time
        analytics_service.record_query(
            question=request.question,
            response_time=elapsed,
            success=False,
        )
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.warning("Unhandled server error: %s", str(e), exc_info=True)
        elapsed = time.time() - start_time
        analytics_service.record_query(
            question=request.question,
            response_time=elapsed,
            success=False,
        )
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/history/{session_id}", response_model=SessionDetailResponse)
async def get_session_history(session_id: str):
    """
    GET endpoint to retrieve full session conversation history.
    Returns all Q&A pairs with timestamps and SQL queries.
    """
    try:
        interactions = memory_service.get_session_interactions(session_id)
        if not interactions:
            return SessionDetailResponse(
                session_id=session_id,
                session_name=memory_service.get_session_name(session_id),
                interactions=[],
                count=0,
            )
        
        # Format for frontend display
        formatted_history = []
        for interaction in interactions:
            formatted_history.append({
                "timestamp": interaction.get("timestamp"),
                "question": interaction.get("question"),
                "response": interaction.get("response"),
                "sql": interaction.get("sql_generated"),
                "row_count": interaction.get("row_count"),
            })
        
        logger.warning(f"Retrieved {len(formatted_history)} interactions for session {session_id}")
        return SessionDetailResponse(
            session_id=session_id,
            session_name=memory_service.get_session_name(session_id),
            interactions=formatted_history,
            count=len(formatted_history),
        )
    except Exception as e:
        logger.warning(f"Error retrieving session history: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error retrieving history: {str(e)}")


@router.get("/schema", response_model=List[str])
async def schema():
    """
    Returns the available database table and column schema metadata.
    """
    try:
        return get_database_schema()
    except Exception as e:
        logger.warning("Schema metadata error: %s", str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Unable to load schema metadata: {str(e)}")


@router.get("/analytics", response_model=AnalyticsResponse)
async def analytics():
    """
    Returns system analytics and performance metrics.
    """
    try:
        stats = analytics_service.get_analytics()
        return AnalyticsResponse(**stats)
    except Exception as e:
        logger.warning("Analytics error: %s", str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Analytics unavailable: {str(e)}")


@router.post("/bi/query")
async def bi_query(request: ChatRequest):
    """
    Dedicated Business Intelligence endpoint for KPI and Power BI dashboard queries.
    
    Handles queries like:
    - "ca 2024" â†’ Chiffre d'affaires for 2024
    - "ca janvier 2025 SAPEC" â†’ January 2025 revenue for SAPEC
    - "encaissement fÃ©vrier 2023 PEM" â†’ Cash in for February 2023, PEM
    
    Returns:
    {
        "kpi_result": "Chiffre d'affaires: 1,200,000 BnFCFA",
        "dashboard_link": "https://app.powerbi.com/...?filter=...",
        "parsed_filters": {
            "kpi_type": "Chiffre d'affaires",
            "year": 2024,
            "month": 1,
            "company": "SAPEC"
        }
    }
    """
    start_time = time.time()
    
    try:
        session_id = request.session_id or memory_service.create_session()
        
        # Parse the BI question
        parsed = bi_assistant.parse_query(request.question)
        
        # Generate response
        kpi_result, dashboard_link = bi_assistant.process_bi_question(request.question)
        
        # Prepare response
        response_data = {
            "kpi_result": kpi_result,
            "dashboard_link": dashboard_link,
            "parsed_filters": {
                "kpi_type": parsed['kpi_type'].value,
                "year": parsed['year'],
                "month": parsed['month'],
                "company": parsed['company'],
                "filter_expression": parsed['filters']
            },
            "session_id": session_id,
        }
        
        # Add to memory
        memory_service.add_interaction(
            session_id,
            request.question,
            "BI_QUERY",
            response_data,
            kpi_result
        )
        
        elapsed = time.time() - start_time
        logger.warning(f"BI query completed in {elapsed:.2f}s")
        
        # Record analytics
        analytics_service.record_query(
            question=request.question,
            response_time=elapsed,
            success=True,
            cache_hit=False,
            model="BI_ASSISTANT",
        )
        
        return response_data
        
    except Exception as e:
        logger.warning(f"BI query error: {str(e)}", exc_info=True)
        elapsed = time.time() - start_time
        analytics_service.record_query(
            question=request.question,
            response_time=elapsed,
            success=False,
        )
        raise HTTPException(status_code=500, detail=f"BI query error: {str(e)}")


@router.get("/bi/is-bi-question")
async def check_bi_question(question: str):
    """
    Check if a question is recognized as a BI query.
    
    Query params:
    - question: The question to analyze
    
    Returns:
    {
        "is_bi_question": true/false,
        "parsed_details": {...}
    }
    """
    try:
        is_bi = bi_assistant.is_bi_question(question)
        parsed = bi_assistant.parse_query(question) if is_bi else None
        
        return {
            "is_bi_question": is_bi,
            "question": question,
            "parsed_details": {
                "kpi_type": parsed['kpi_type'].value if parsed else None,
                "year": parsed['year'] if parsed else None,
                "month": parsed['month'] if parsed else None,
                "company": parsed['company'] if parsed else None,
            } if parsed else None
        }
    except Exception as e:
        logger.warning(f"BI question check error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error checking question: {str(e)}")


@router.post("/embeddings/preload")
async def preload_sql_embeddings(request: dict):
    """
    Preload embeddings from a SQL table or custom query.
    
    Body (JSON):
    - table_name: Name to store embeddings under
    - sql_query: Custom SQL query (if not using default SELECT *)
    - text_columns: Optional list of columns to embed
    
    Example:
    {
        "table_name": "Customer_DW",
        "sql_query": "SELECT TOP 100 No_, Name FROM Customer_DW",
        "text_columns": ["No_", "Name"]
    }
    """
    try:
        table_name = request.get("table_name")
        sql_query = request.get("sql_query")
        text_columns = request.get("text_columns")
        
        if sql_query:
            results = execute_query(sql_query)
        else:
            results = execute_query(f"SELECT TOP 100 * FROM {table_name}")
        
        vs = get_pinecone_store()
        count = vs.upsert_table(table_name, results, text_columns)
        
        return {
            "success": True,
            "table": table_name,
            "embeddings_stored": count,
            "message": f"Stored {count} embeddings for {table_name}"
        }
    except Exception as e:
        logger.warning(f"Preload embeddings error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error preloading embeddings: {str(e)}")


@router.get("/embeddings/stats")
async def embedding_stats():
    """Get statistics about stored embeddings."""
    try:
        vs = get_pinecone_store()
        stats = vs.get_stats()
        return stats
    except Exception as e:
        logger.warning(f"Embedding stats error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting stats: {str(e)}")


@router.get("/embeddings/indexed-tables")
async def indexed_tables():
    """Return which database tables are currently represented in Pinecone."""
    try:
        ps = get_pinecone_store()
        db_tables = get_database_tables()
        indexed = []
        missing = []

        for full_name in db_tables:
            table_name = full_name.split('.')[-1]
            try:
                results = ps.search(table_name, table_name, top_k=1)
                if results:
                    indexed.append({
                        "table": table_name,
                        "indexed": True,
                        "sample_text": results[0].get("text", "")
                    })
                else:
                    missing.append({"table": table_name, "indexed": False})
            except Exception as e:
                missing.append({"table": table_name, "indexed": False, "error": str(e)})

        return {
            "total_tables": len(db_tables),
            "indexed_tables": len(indexed),
            "missing_tables": len(missing),
            "tables": indexed + missing,
        }
    except Exception as e:
        logger.warning(f"Indexed tables error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error checking indexed tables: {str(e)}")


@router.delete("/embeddings/clear")
async def clear_sql_embeddings(index_name: str = None):
    """Clear stored SQL embeddings."""
    try:
        vs = get_pinecone_store()
        if index_name:
            cleared = vs.delete_table(index_name)
        else:
            vs.clear_all()
            cleared = True
        return {
            "success": True,
            "cleared": cleared,
            "message": f"Cleared: {cleared}"
        }
    except Exception as e:
        logger.warning(f"Clear embeddings error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error clearing embeddings: {str(e)}")


@router.get("/embeddings/search")
async def search_embeddings(query: str, table_name: str = None, top_k: int = 5):
    """
    Search embeddings across tables.
    
    Query params:
    - query: Search query text
    - table_name: Specific table (optional, searches all if not provided)
    - top_k: Number of results (default 5)
    """
    try:
        vs = get_pinecone_store()
        if table_name:
            results = vs.search(query, table_name, top_k)
        else:
            results = vs.search_all(query, top_k)
        
        return {
            "query": query,
            "table": table_name,
            "results": results,
            "count": len(results)
        }
    except Exception as e:
        logger.warning(f"Search embeddings error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error searching: {str(e)}")


@router.post("/embeddings/save")
async def save_embeddings(table_name: str = None):
    """Save embeddings - Pinecone handles persistence automatically."""
    try:
        return {
            "success": True,
            "message": "Pinecone handles persistence automatically"
        }
    except Exception as e:
        logger.warning(f"Save embeddings error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error saving: {str(e)}")


@router.post("/embeddings/load")
async def load_embeddings(table_name: str = None):
    """Load embeddings - Pinecone handles persistence automatically."""
    try:
        return {
            "success": True,
            "message": "Pinecone handles persistence automatically"
        }
    except Exception as e:
        logger.warning(f"Load embeddings error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error loading: {str(e)}")


def _find_date_columns(cursor, schema, table_name):
    """Find date/datetime columns in a table, preferring known patterns."""
    date_keywords = [
        "Posting Date", "Datesysteme", "Document Date", "Closed at Date",
        "Due Date", "Date Key", "Date", "Created",
    ]
    cursor.execute(
        f"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
        f"WHERE TABLE_SCHEMA = '{schema}' AND TABLE_NAME = '{table_name}' "
        f"AND DATA_TYPE IN ('date', 'datetime', 'datetime2', 'smalldatetime')"
    )
    date_cols = [r[0] for r in cursor.fetchall()]
    for preferred in date_keywords:
        if preferred in date_cols:
            return [preferred]
    return date_cols


def _rebuild_all_embeddings_task() -> Dict[str, Any]:
    """
    Rebuild embeddings for allowed DW tables.
    This helper can be run directly or as a background task.
    """
    try:
        vs = get_pinecone_store()

        unwanted_tables = [
            "Value_Entry_DW",
            "Customer_ledger_entry_DW",
            "Detailed_Cust_ledg_entry_DW",
            "Vendor_ledg_entry_DW",
            "Detailed_Vendor_ledg_entry_DW",
            "Item_ledger_entry_DW",
        ]
        for table_name in unwanted_tables:
            try:
                vs.delete_table(table_name)
                logger.info(f"Removed unwanted Pinecone table vectors: {table_name}")
            except Exception:
                pass

        db_tables = []
        for full_table_name in get_database_tables():
            schema, table_name = full_table_name.split('.', 1)
            db_tables.append((schema, table_name))

        logger.info(f"Discovered {len(db_tables)} allowed DW tables for rebuild")

        uploaded = {}
        skipped = {}
        total = 0

        for schema, table_name in db_tables:
            try:
                existing = vs.index.fetch(ids=[f"{table_name}_0"])
                if existing and existing.get("vectors"):
                    skipped[table_name] = "already exists"
                    continue
            except Exception:
                pass

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(f"SELECT COUNT(*) FROM [{schema}].[{table_name}]")
            row_count = cursor.fetchone()[0]

            if row_count <= 25000:
                sql_query = f"SELECT * FROM [{schema}].[{table_name}]"
            else:
                date_cols = _find_date_columns(cursor, schema, table_name)
                if date_cols:
                    sql_query = f"SELECT TOP 3000 * FROM [{schema}].[{table_name}] ORDER BY [{date_cols[0]}] DESC"
                else:
                    sql_query = f"SELECT TOP 3000 * FROM [{schema}].[{table_name}]"

            cursor.execute(sql_query)
            columns = [desc[0] for desc in cursor.description]
            rows_raw = cursor.fetchall()
            rows = [dict(zip(columns, row)) for row in rows_raw]
            conn.close()

            count = vs.upsert_table(table_name, rows)
            uploaded[table_name] = count
            total += count
            logger.info(f"  {table_name}: {count} rows uploaded")

        return {
            "success": True,
            "uploaded": uploaded,
            "skipped": skipped,
            "total_new": total,
            "message": f"Uploaded {len(uploaded)} new tables ({total} rows), skipped {len(skipped)} existing"
        }
    except Exception as e:
        logger.warning(f"Rebuild all error: {str(e)}")
        return {
            "success": False,
            "message": str(e),
        }


@router.post("/embeddings/rebuild-all")
async def rebuild_all_embeddings(background_tasks: BackgroundTasks):
    """
    Start a rebuild of allowed DW embeddings in the background.
    Returns immediately so the HTTP client does not time out.
    """
    background_tasks.add_task(_rebuild_all_embeddings_task)
    return {
        "success": True,
        "message": "Rebuild started in background. Check backend logs for completion.",
    }

