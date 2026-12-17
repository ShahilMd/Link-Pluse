from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_env
from app.database import get_db
from app.routes import analytics_router, api_router, events_router, redirect_router
from app.routes_bio import bio_router
from app.routes_campaigns import campaigns_router
from app.routes_creator import router as creator_router
from app.routes_public import public_bio_router

app = FastAPI(
    title="LinkPulse API",
    description="URL shortening and analytics service",
    version="0.1.0",
)

# The public bio page renders on the web app's origin and sends its two
# beacons straight here. Only those origins are allowed, only a JSON POST,
# and no credentials ever travel with them (API_SPEC.md section 7).
_bio_event_origins = get_env.bio_event_origins()

if _bio_event_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_bio_event_origins,
        allow_methods=["POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
        max_age=600,
    )

@app.get("/health", tags=["Health Check"])
def health_check():
    """Health check endpoint to verify that the API is running."""
    return {"status": "OK"}

@app.get("/health/db", tags=["Health Check"])
def health_check_db(db: Session = Depends(get_db)):

    try:
        result = db.execute(text("SELECT 1")).fetchone()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        )

    if result[0] == 1:
        return {"database": "connected"}
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        )
    



app.include_router(api_router)
app.include_router(analytics_router)
app.include_router(campaigns_router)
app.include_router(events_router)
app.include_router(bio_router)
app.include_router(public_bio_router)
app.include_router(creator_router)
app.include_router(redirect_router)
