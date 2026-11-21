from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.config import get_settings
from app.database import init_db
from app.routers import auth

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(title="RedCube Automation", version="1.0.0", lifespan=lifespan)

# Временно отключим статику и шаблоны, чтобы сервер запустился без них
# app.mount("/static", StaticFiles(directory="app/static"), name="static")
# templates = Jinja2Templates(directory="app/templates")

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])

@app.get("/healthz")
async def healthz():
    return {"ok": True}

@app.get("/")
async def root():
    return JSONResponse({"status": "RedCube API is running. Frontend coming soon."})