"""Configure the DegreeGuard API and its startup and request handling."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import PRODUCTION, settings
from app.database import init_db
from app.routers import auth, institutions, certificates, verification, dashboard


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create missing tables before accepting requests on this worker."""
    init_db()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="DegreeGuard",
    description="Academic Certificate Verification System",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Allow local Vite origins only during development.
origins = [settings.FRONTEND_URL]
if not PRODUCTION:
    origins.extend(["http://localhost:5173", "http://127.0.0.1:5173"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    # Preserve the standard field-level error format outside authentication.
    if not request.url.path.startswith("/api/auth/"):
        return await request_validation_exception_handler(request, error)

    # FastAPI validation errors can include the submitted password or entire body.
    issue = error.errors()[0]
    messages = {
        "email": "Enter a valid email address.",
        "full_name": "Enter a full name of up to 255 characters.",
        "password": "Enter a password of at least 8 characters.",
        "confirm_password": "Confirm your password.",
    }
    if issue["type"] == "extra_forbidden":
        message = "Unexpected registration field."
    elif request.url.path.endswith("/login"):
        message = "Enter your email and password."
    else:
        message = messages.get(issue["loc"][-1], "Check your registration details.")
    return JSONResponse(status_code=422, content={"detail": message})


# Mount each router under the common API base used by the frontend.
app.include_router(auth.router, prefix="/api")
app.include_router(institutions.router, prefix="/api")
app.include_router(certificates.router, prefix="/api")
app.include_router(verification.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/api/health")
def health_check():
    # This is a liveness check. It does not query the database or run OCR.
    return {"status": "ok", "version": "1.0.0", "engine": "FastAPI + Tesseract"}


if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=not PRODUCTION)
