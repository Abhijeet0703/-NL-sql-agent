"""
Centralized configuration for the NL-SQL Agent.
Reads from environment variables with sensible defaults.
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DB_PATH = os.getenv("DB_PATH", "data/store.db")
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
LOG_DIR = os.getenv("LOG_DIR", "logs")
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))


def validate():
    """Check that required config is present. Exit early with a clear message if not."""
    if not GEMINI_API_KEY:
        print("Error: GEMINI_API_KEY not set.")
        print("Copy .env.example to .env and add your key:")
        print("  cp .env.example .env")
        sys.exit(1)
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}")
        print("Run setup first:  python setup_db.py")
        sys.exit(1)
