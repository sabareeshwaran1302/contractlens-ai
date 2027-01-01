"""ContractLens FastAPI application entry point."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import router
from .database import SessionLocal, init_db

app = FastAPI(
    title="ContractLens API",
    version="1.0.0",
    description=(
        "ContractLens — Understand Every Clause. Track Every Obligation. Never Miss a Commitment. "
        "Evidence-backed contract review: the model proposes, the code verifies, the human decides."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.on_event("startup")
def _startup():
    config.ensure_dirs()
    init_db()
    if config.demo_mode():
        # DEMO_MODE=1: seed the synthetic sample contracts on first start.
        from .models import Contract
        from .services.demo_seed import seed_demo

        db = SessionLocal()
        try:
            if db.query(Contract).count() == 0:
                seed_demo(db)
        finally:
            db.close()


# Serve the built frontend (frontend/dist) when it exists, so the app can run as one service.
_DIST = config.BACKEND_DIR.parent / "frontend" / "dist"
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api"):
            return {"detail": "Not found"}
        candidate = _DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_DIST / "index.html"))
