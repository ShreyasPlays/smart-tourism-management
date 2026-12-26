"""
Application configuration.

Values are read from environment variables (or a `.env` file in this
folder - copy `.env.example` to `.env`). Database credentials are NEVER
hard-coded in the source code.
"""
import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    # --- MySQL ---
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_NAME = os.getenv("DB_NAME", "smart_tourism")
    # least-privilege application account (see database/security.sql);
    # falls back to root for a quick local start
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")

    # account used ONLY by init_db.py to create the database
    DB_ADMIN_USER = os.getenv("DB_ADMIN_USER", os.getenv("DB_USER", "root"))
    DB_ADMIN_PASSWORD = os.getenv("DB_ADMIN_PASSWORD", os.getenv("DB_PASSWORD", ""))

    # --- Security ---
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me-in-.env")
    TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))

    # --- App ---
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"
    PORT = int(os.getenv("PORT", "5000"))
    FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend"))
    DATABASE_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "database"))
    LOG_FILE = os.path.join(BASE_DIR, "logs", "app.log")

    # --- Hybrid Chatbot LLM (optional; falls back to offline ML + RAG when unset) ---
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").strip().rstrip("/")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()

    @classmethod
    def database_url(cls, db_name=None, admin=False):
        user = cls.DB_ADMIN_USER if admin else cls.DB_USER
        pwd = cls.DB_ADMIN_PASSWORD if admin else cls.DB_PASSWORD
        name = cls.DB_NAME if db_name is None else db_name
        from urllib.parse import quote_plus
        return (f"mysql+pymysql://{quote_plus(user)}:{quote_plus(pwd)}@{cls.DB_HOST}:{cls.DB_PORT}/{name}"
                "?charset=utf8mb4")
