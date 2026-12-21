import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")

# Storage directories
UPLOAD_DIR = PROJECT_ROOT / "uploads"
DOCUMENT_DIR = UPLOAD_DIR / "documents"
IMAGE_DIR = UPLOAD_DIR / "images"

REPORT_DIR = PROJECT_ROOT / "generated_reports"
GENERATED_IMAGE_DIR = PROJECT_ROOT / "generated_images"

for directory in (
    DOCUMENT_DIR,
    IMAGE_DIR,
    REPORT_DIR,
    GENERATED_IMAGE_DIR,
):
    directory.mkdir(parents=True, exist_ok=True)

# Ollama configuration
OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434"
).rstrip("/")

OLLAMA_CHAT_MODEL = os.getenv(
    "OLLAMA_CHAT_MODEL",
    "llama3.2:3b"
)

OLLAMA_VISION_MODEL = os.getenv(
    "OLLAMA_VISION_MODEL",
    "qwen2.5vl:3b"
)

# Upload configuration
MAX_UPLOAD_SIZE_MB = int(
    os.getenv("MAX_UPLOAD_SIZE_MB", "25")
)

MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024

# Image generation provider
IMAGE_GENERATION_PROVIDER = os.getenv(
    "IMAGE_GENERATION_PROVIDER",
    "none"
)

IMAGE_GENERATION_API_KEY = os.getenv(
    "IMAGE_GENERATION_API_KEY",
    ""
)

IMAGE_GENERATION_MODEL = os.getenv(
    "IMAGE_GENERATION_MODEL",
    ""
)

# Email configuration
EMAIL_PROVIDER = os.getenv(
    "EMAIL_PROVIDER",
    "none"
)

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "")

# Alert configuration
AUTOMATIC_ALERTS_ENABLED = (
    os.getenv("AUTOMATIC_ALERTS_ENABLED", "false").lower()
    == "true"
)

ALERT_CHECK_INTERVAL_MINUTES = int(
    os.getenv("ALERT_CHECK_INTERVAL_MINUTES", "60")
)

# Security
ALLOWED_UPLOAD_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".doc",
    ".txt",
    ".csv",
    ".xlsx",
    ".xls",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}

# Application
APP_NAME = "CHAINIQ Supply Chain Intelligence"
APP_VERSION = "2.0.0"