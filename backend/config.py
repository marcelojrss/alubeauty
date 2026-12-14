import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-alu-beauty-troque-em-producao")
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    PORT = int(os.getenv("PORT", "5000"))
    BASE_URL = os.getenv("BASE_URL", "http://localhost:5000").rstrip("/")

    _db_path = os.getenv("DATABASE_PATH", "backend/alu_beauty.db")
    DATABASE_PATH = str((PROJECT_ROOT / _db_path).resolve()) if not os.path.isabs(_db_path) else _db_path

    ADMIN_DEFAULT_NAME = os.getenv("ADMIN_DEFAULT_NAME", "Administradora Alu Beauty")
    ADMIN_DEFAULT_EMAIL = os.getenv("ADMIN_DEFAULT_EMAIL", "admin@alubeauty.com").strip().lower()
    ADMIN_DEFAULT_PASSWORD = os.getenv("ADMIN_DEFAULT_PASSWORD", "alubeauty123")

    CLINIC_NAME = os.getenv("CLINIC_NAME", "Alu Beauty - Estética & Bem-Estar")
    CLINIC_EMAIL = os.getenv("CLINIC_EMAIL", "contato@alubeauty.com").strip()
    CLINIC_WHATSAPP = os.getenv("CLINIC_WHATSAPP", "5531999999999").strip()

    EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "console").strip().lower()
    EMAIL_FROM = os.getenv("EMAIL_FROM", "Alu Beauty <no-reply@alubeauty.com>")
    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()

    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "").strip()
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    SLOT_STEP_MINUTES = int(os.getenv("SLOT_STEP_MINUTES", "30"))
    MIN_ADVANCE_MINUTES = int(os.getenv("MIN_ADVANCE_MINUTES", "60"))
    ENABLE_SCHEDULER = os.getenv("ENABLE_SCHEDULER", "true").lower() == "true"
    JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "12"))
