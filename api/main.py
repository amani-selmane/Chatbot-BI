# api/main.py
# This is the main entry point for the FastAPI application.
# It sets up the app, includes routes, and handles startup configurations.

import sys
import logging
import io

# Force UTF-8 encoding for stdout to handle Unicode characters
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from api.routes.chat import router as chat_router
from config.settings import settings
from services.rag_service import get_rag_service

logging.basicConfig(level=logging.INFO, encoding='utf-8')


class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"

    def render(self, content) -> bytes:
        import json
        return json.dumps(content, ensure_ascii=False, allow_nan=False).encode("utf-8")


app = FastAPI(
    title="Decisia - Backend BI Intelligent",
    description="Un assistant intelligent qui convertit les questions metier en requetes SQL, les execute, et genere des insights precis.",
    version="2.0.0",
    default_response_class=UTF8JSONResponse,
)

# Add CORS middleware for Streamlit frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the chat router
app.include_router(chat_router, prefix="/api", tags=["chat"])

@app.on_event("startup")
async def startup_event():
    """Log startup without blocking heavy service initialization."""
    logging.info("Decisia backend startup complete - services will initialize lazily on demand.")

@app.get("/")
async def root():
    """
    Root endpoint to check if the API is running.
    """
    return {"message": "Decisia - Assistant BI Intelligent est actif", "version": "2.0.0"}

# To run the app: uvicorn api.main:app --reload --host 0.0.0.0 --port 8000