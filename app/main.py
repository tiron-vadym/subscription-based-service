from pathlib import Path
from typing import Any, cast

import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi import Query
from starlette.middleware import Middleware
from starlette.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.api.routes import api_router
from app.core.logging import setup_logging
from app.web.routes import router as web_router
from app.db import engine
from app.models import Subscription, SubscriptionStatus


def create_app() -> FastAPI:
    setup_logging()
    fastapi_app = FastAPI(
        title="Subscription Service",
        middleware=[
            Middleware(
                cast(Any, CORSMiddleware),
                allow_origins=["*"],
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )
        ],
    )

    fastapi_app.mount(
        "/static",
        StaticFiles(directory=str(Path(__file__).parent / "web" / "static")),
        name="static",
    )

    fastapi_app.include_router(web_router)
    fastapi_app.include_router(api_router, prefix="/api/v1")


    @fastapi_app.get("/health")
    def health():
        return {"status": "ok"}

    @fastapi_app.get("/success")
    def success(session_id: str | None = Query(default=None)):
        # Stripe redirects immediately; webhook activation can lag slightly.
        # Wait a short time (best-effort) so the dashboard reflects updated status.
        if session_id:
            deadline = time.time() + 10  # seconds
            while time.time() < deadline:
                with Session(engine) as db:
                    sub = db.execute(
                        select(Subscription).where(
                            Subscription.current_checkout_session_id == session_id
                        )
                    ).scalars().first()
                    if sub and sub.status == SubscriptionStatus.active:
                        break
                time.sleep(0.5)

        return RedirectResponse(url="/")

    @fastapi_app.get("/cancel")
    def cancel():
        # Redirect back to dashboard if checkout was cancelled.
        return RedirectResponse(url="/")

    return fastapi_app


app = create_app()
