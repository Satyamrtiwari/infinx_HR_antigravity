"""
main.py
FastAPI application entry point.

Startup sequence (via lifespan):
  1. validate_config()  — raises immediately if GROQ_API_KEY is missing
  2. init_db()          — creates SQLite tables if they don't exist
  3. load_model()       — loads sentence-transformer model into memory

Run: uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from app.config import validate_config
from app.database import init_db
from app.services.embeddings import load_model
from app.routes import analyzer, jobs as jobs_router

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("═" * 60)
    logger.info("  Infinx HR Analyzer — Starting up")
    logger.info("═" * 60)

    validate_config()          # raises RuntimeError if GROQ_API_KEY missing
    await init_db()            # create DB tables
    load_model()               # load sentence-transformer into memory

    logger.info("═" * 60)
    logger.info("  All systems ready.  http://localhost:8000")
    logger.info("═" * 60)

    yield

    logger.info("Infinx HR Analyzer — Shutting down.")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Infinx HR Analyzer",
    description="AI-powered Resume JD Matching & Candidate Sourcing Portal",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# API routers
app.include_router(analyzer.router, prefix="/api/v1")
app.include_router(jobs_router.router, prefix="/api/v1")


# ── Page routes (server-rendered) ─────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/results/{job_id}", response_class=HTMLResponse, include_in_schema=False)
async def results_page(request: Request, job_id: int):
    return templates.TemplateResponse(
        request=request, name="results.html", context={"job_id": job_id}
    )


@app.get("/candidate/{candidate_id}", response_class=HTMLResponse, include_in_schema=False)
async def candidate_page(request: Request, candidate_id: int):
    return templates.TemplateResponse(
        request=request, name="candidate_detail.html", context={"candidate_id": candidate_id}
    )


@app.get("/jobs", response_class=HTMLResponse, include_in_schema=False)
async def jobs_page(request: Request):
    return templates.TemplateResponse(request=request, name="jobs.html")


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health():
    return {"status": "ok", "version": "1.0.0", "service": "Infinx HR Analyzer"}


# ── Error handlers ────────────────────────────────────────────────────────────

@app.exception_handler(404)
async def not_found(request: Request, exc):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "Not found", "detail": str(exc.detail)}, status_code=404)
    return templates.TemplateResponse(
        request=request,
        name="base.html",
        context={"page_error": "404 — Page not found"},
        status_code=404,
    )


@app.exception_handler(500)
async def server_error(request: Request, exc):
    logger.error(f"Unhandled 500: {exc}")
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "Internal server error"}, status_code=500)
    return templates.TemplateResponse(
        request=request,
        name="base.html",
        context={"page_error": "500 — Internal server error"},
        status_code=500,
    )