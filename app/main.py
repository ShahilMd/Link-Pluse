from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine
from app.routes import api_router, redirect_router

app = FastAPI(
    title="LinkPulse API",
    description="URL shortening and analytics service",
    version="0.1.0",
)

@app.get("/health", tags=["Health Check"])
def health_check():
    """Health check endpoint to verify that the API is running."""
    return {"status": "OK"}

@app.get("/health/db", tags=["Health Check"])
def health_check_db():
    
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).fetchone()
        
        if result[0] == 1:
            return {"database": "connected"}
        else:
            return {"status": "Database connection failed"}
    



app.include_router(api_router)
app.include_router(redirect_router)


