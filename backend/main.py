from functools import lru_cache
from fastapi import FastAPI,HTTPException
from fastapi.responses import JSONResponse
from .service import EnvironmentalService
from .storage import Cache,legacy_audit

app=FastAPI(title="Urban Pulse API",version="3.3")

@lru_cache(maxsize=1)
def service():
    return EnvironmentalService(Cache())

@app.get("/health")
def health():
    return {"status":"ok","version":"3.3"}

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
