"""Punto de entrada principal de la aplicaciÃƒÆ’Ã‚Â³n FastAPI."""
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.config import settings
from app.db.database import Base, engine, get_db
import app.models  # noqa: F401 ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“ registra todos los modelos en Base.metadata
from app.routers import auth_router, pedidos_router, productos_router, usuarios_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Crea todas las tablas e inicializa el catÃƒÆ’Ã‚Â¡logo si estÃƒÆ’Ã‚Â¡ vacÃƒÆ’Ã‚Â­o."""
    Base.metadata.create_all(bind=engine)
    # MigraciÃƒÆ’Ã‚Â³n defensiva: asegurar columna categoria en SQLite si la tabla productos ya existÃƒÆ’Ã‚Â­a
    try:
        with engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(productos)"))
            columnas = [row[1] for row in result.fetchall()]
            if "categoria" not in columnas:
                conn.execute(text("ALTER TABLE productos ADD COLUMN categoria VARCHAR(100)"))
                conn.commit()
    except Exception:
        pass

    try:
        from app.seed import seed_productos
        seed_productos()
    except Exception as exc:
        import logging
        logging.getLogger("uvicorn.error").warning("Aviso durante seeding inicial: %s", exc)
    yield


# InicializaciÃƒÆ’Ã‚Â³n de la aplicaciÃƒÆ’Ã‚Â³n FastAPI con metadata descriptiva
app = FastAPI(
    lifespan=lifespan,
    title=settings.PROJECT_NAME,
    description=(
        "Backend profesional de E-Commerce conforme a la Ley 24.240 de Defensa del Consumidor, "
        "DisposiciÃƒÆ’Ã‚Â³n 954/2025 (BotÃƒÆ’Ã‚Â³n de Arrepentimiento) y Ley 25.326 de ProtecciÃƒÆ’Ã‚Â³n de Datos Personales."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ConfiguraciÃƒÆ’Ã‚Â³n de CORSMiddleware
# En desarrollo: acepta todos los orÃƒÆ’Ã‚Â­genes de la lista del .env (incluye todos los puertos de Vite)
_cors_origins = settings.origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_origin_regex="https://.*",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


class StaticConCache(StaticFiles):
    async def get_response(self, path, scope):
        respuesta = await super().get_response(path, scope)
        if respuesta.status_code == 200:
            respuesta.headers["Cache-Control"] = "public, max-age=2592000, immutable"
        return respuesta


# CreaciÃƒÆ’Ã‚Â³n garantizada y montaje del directorio de archivos estÃƒÆ’Ã‚Â¡ticos
Path("uploads/productos").mkdir(parents=True, exist_ok=True)
Path("app/static/demo").mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticConCache(directory="uploads"), name="static")
app.mount("/demo", StaticConCache(directory="app/static/demo"), name="demo")

# InclusiÃƒÆ’Ã‚Â³n modular de routers
app.include_router(auth_router)
app.include_router(productos_router)
app.include_router(pedidos_router)
app.include_router(usuarios_router)


@app.get("/salud", tags=["Salud"])
def salud(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"estado": "ok", "base": "ok"}


@app.get(
    "/",
    tags=["General"],
    summary="Estado de la API y marco normativo",
    description="Endpoint raÃƒÆ’Ã‚Â­z de verificaciÃƒÆ’Ã‚Â³n de disponibilidad y conformidad legal.",
)
def root() -> dict[str, str]:
    """Retorna el estado de disponibilidad y cumplimiento legal del servicio."""
    return {
        "proyecto": settings.PROJECT_NAME,
        "status": "online",
        "normativa": (
            "En cumplimiento estricto con la Ley 24.240 (Defensa del Consumidor), "
            "DisposiciÃƒÆ’Ã‚Â³n 954/2025 y Ley 25.326 (ProtecciÃƒÆ’Ã‚Â³n de los Datos Personales)."
        ),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
