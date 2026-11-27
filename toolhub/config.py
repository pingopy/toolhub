"""Constantes e caminhos do ToolHub."""
import os
import re

# Raiz do projeto (uma pasta acima de toolhub/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
COOKIES_PATH = os.path.join(BASE_DIR, "cookies.txt")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

MAX_CONTENT_LENGTH = 2 * 1024 * 1024 * 1024  # 2 GB
FILE_TTL_SECONDS = 2 * 60 * 60  # precisa bater com FILE_TTL_MS do front
CONVERT_TIMEOUT_SECONDS = 30 * 60

# Traduzir PDF usa a API gratuita da NVIDIA (limite de requisições por minuto)
MAX_TRANSLATE_PAGES = 50
MAX_TRANSLATE_BYTES = 50 * 1024 * 1024  # 50 MB

VIDEO_FORMATS = {"mp4", "webm", "avi", "mov", "mkv", "mp3"}
IMAGE_FORMATS = {"jpg", "png", "webp", "original"}
YT_FORMATS = {"mp4", "mp3"}
YT_URL_RE = re.compile(r"^https?://([a-z0-9-]+\.)?(youtube\.com|youtu\.be)/", re.I)

PDF_INPUT_EXTS = {"pdf"}
IMAGE_INPUT_EXTS = {"jpg", "jpeg", "png", "webp"}
VIDEO_INPUT_EXTS = {"mp4", "mkv", "avi", "mov", "webm", "flv", "wmv", "m4v", "mpg", "mpeg", "3gp"}


def ensure_dirs():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
