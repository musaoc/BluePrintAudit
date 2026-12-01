"""
Configuration module for BlueprintAudit AI.
Loads environment variables and sets system defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory of the repository
BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file
load_dotenv(BASE_DIR / ".env")

# Gemini API Settings
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ALLOW_SERVER_GEMINI_KEY = os.getenv("ALLOW_SERVER_GEMINI_KEY", "true").lower() in ("1", "true", "yes")
raw_models = os.getenv(
    "GEMINI_MODELS",
    "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.7-flash,gemini-3.1-flash-lite",
)
GEMINI_MODELS = [m.strip() for m in raw_models.split(",") if m.strip()]

# Public Deployment & Upload Safety Limits
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))
JOB_TTL_SECONDS = int(os.getenv("JOB_TTL_SECONDS", "3600"))

# Knowledge Graph Settings
GRAPH_BACKEND = os.getenv("GRAPH_BACKEND", "networkx").lower()
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

# Output directory for generated reports and annotated PDFs
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
