"""Load local development settings or the production service environment."""

import os
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
# Render supplies RENDER automatically. Other hosts can opt in explicitly.
default_env = "production" if os.getenv("RENDER") == "true" else "development"
environment = os.getenv("DEGREEGUARD_ENV", default_env)
if environment not in ("development", "production"):
    raise RuntimeError("DEGREEGUARD_ENV must be development or production")
PRODUCTION = environment == "production"

# Choose the environment before a local .env file can affect the decision.
if not PRODUCTION:
    load_dotenv(BACKEND_DIR / ".env")


class Settings:
    """Validate the service configuration at import time."""

    HOST: str = os.getenv("HOST", "0.0.0.0" if PRODUCTION else "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))

    if PRODUCTION:
        for key in ("DATABASE_URL", "SECRET_KEY", "FRONTEND_URL"):
            if not os.getenv(key, "").strip():
                raise RuntimeError(f"Production requires {key}")
        DATABASE_URL = os.environ["DATABASE_URL"]
        SECRET_KEY = os.environ["SECRET_KEY"]
        FRONTEND_URL = os.environ["FRONTEND_URL"].rstrip("/")
        origin = urlsplit(FRONTEND_URL)
        if (origin.scheme != "https" or not origin.hostname or origin.username is not None
                or origin.path or origin.query or origin.fragment):
            raise RuntimeError("FRONTEND_URL must be an HTTPS origin without a path")
    else:
        FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
        # Never use an inherited database URL for local development.
        DATABASE_URL = f"sqlite:///{(BACKEND_DIR / 'data' / 'development.db').as_posix()}"
        # A temporary key invalidates local tokens on restart.
        SECRET_KEY = os.getenv("SECRET_KEY") or token_urlsafe(32)

    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    # The default token lifetime is seven days, expressed in minutes.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))
    if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive")
    MAX_FILE_SIZE: int = int(os.getenv("MAX_FILE_SIZE", "10485760"))
    if MAX_FILE_SIZE <= 0:
        raise RuntimeError("MAX_FILE_SIZE must be positive")
    # An empty override lets pytesseract find the executable on PATH.
    TESSERACT_CMD: str = os.getenv("TESSERACT_CMD") or "tesseract"


settings = Settings()
