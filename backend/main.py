from functools import lru_cache
from fastapi import FastAPI,HTTPException
from fastapi.responses import JSONResponse
from . import __version__
from .service import EnvironmentalService
from .evidence import quality_report
from .storage import create_cache,legacy_audit

app=FastAPI(title="Urban Pulse API",version=__version__)

@lru_cache(maxsize=1)
def service():
    return EnvironmentalService(create_cache())

@app.get("/health")
def health():
    return {"status":"ok","version":__version__}

@app.get("/snapshot")
def snapshot(days:int=7):
    try:return JSONResponse(content=service().snapshot(days=days))
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

@app.post("/refresh")
def refresh(days:int=7):
    try:return JSONResponse(content=service().snapshot(days=days,force=True))
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

@app.get("/legacy")
def legacy():
    return legacy_audit()

@app.get("/ingestion")
def ingestion():
    return service().cache.recent_fetches()

@app.get("/quality")
def quality(days:int=7):
    """Coverage and returned model-grid diagnostics for the requested window."""
    try:return quality_report(service().snapshot(days=days))
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
