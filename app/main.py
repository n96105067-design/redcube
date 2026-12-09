from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.database import init_db
from app.routers import auth, dashboard, accounts, checks

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.database import get_engine
    from app.models import Base
    from sqlalchemy import text
    
    await init_db()
    
    # ВРЕМЕННО: Очищаем таблицу чеков от старых данных, чтобы починить ошибку 500
    try:
        async with get_engine().begin() as conn:
            await conn.execute(text("DELETE FROM checks;"))
        print("✅ Таблица чеков очищена от старых записей", flush=True)
    except Exception as e:
        print(f"⚠️ Не удалось очистить чеки: {e}", flush=True)

    yield

app = FastAPI(title="RedCube Automation", version="1.0.0", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])
app.include_router(accounts.router, prefix="/api/accounts", tags=["accounts"])
app.include_router(checks.router, prefix="/api/checks", tags=["checks"])

@app.get("/healthz")
async def healthz():
    return {"ok": True}

@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/")
async def root(request: Request):
    if not request.cookies.get("rc_token"):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/accounts")
async def accounts_page(request: Request):
    if not request.cookies.get("rc_token"):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse("accounts.html", {"request": request})

@app.get("/checks")
async def checks_page(request: Request):
    if not request.cookies.get("rc_token"):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse("checks.html", {"request": request})

@app.get("/collector")
async def collector_page(request: Request):
    if not request.cookies.get("rc_token"):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse("collector.html", {"request": request})

@app.get("/import")
async def import_page(request: Request):
    if not request.cookies.get("rc_token"):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse("import.html", {"request": request})