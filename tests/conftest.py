"""
Configuración de fixtures compartidos para la suite de tests.
Usa SQLite en memoria con StaticPool para aislar completamente los tests
de cualquier base de datos real (Render / Neon).
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app

# ─── Motor SQLite en memoria – completamente aislado ───────────────────────────
SQLITE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Aplica el override antes de que se instancie cualquier cliente
app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    """Crea todas las tablas una sola vez para toda la sesión de tests."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="session")
def client(create_tables):
    """TestClient reutilizable para toda la sesión."""
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c


# ─── Datos de prueba ───────────────────────────────────────────────────────────
CLIENTE_EMAIL = "cliente_test@ejemplo.com"
CLIENTE_PASSWORD = "ClientePass123!"

ADMIN_EMAIL = "admin_test@ejemplo.com"
ADMIN_PASSWORD = "AdminPass123!"
ADMIN_SECRET = "STICKER_ADMIN_2026"


@pytest.fixture(scope="session")
def usuario_cliente(client):
    """Registra y devuelve los datos del usuario cliente de prueba."""
    res = client.post(
        "/auth/register",
        json={
            "nombre": "Cliente Test",
            "email": CLIENTE_EMAIL,
            "password": CLIENTE_PASSWORD,
            "acepto_tratamiento": True,
        },
    )
    assert res.status_code == 201, f"Registro cliente falló: {res.text}"
    return res.json()


@pytest.fixture(scope="session")
def token_cliente(client, usuario_cliente):
    """Token JWT de acceso del usuario cliente."""
    res = client.post(
        "/auth/login",
        data={"username": CLIENTE_EMAIL, "password": CLIENTE_PASSWORD},
    )
    assert res.status_code == 200, f"Login cliente falló: {res.text}"
    return res.json()["access_token"]


@pytest.fixture(scope="session")
def usuario_admin(client):
    """Registra y devuelve los datos del usuario administrador de prueba."""
    res = client.post(
        "/auth/register",
        json={
            "nombre": "Admin Test",
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD,
            "acepto_tratamiento": True,
            "admin_secret": ADMIN_SECRET,
        },
    )
    assert res.status_code == 201, f"Registro admin falló: {res.text}"
    data = res.json()
    assert data["rol"] == "admin", f"El usuario no obtuvo rol admin: {data}"
    return data


@pytest.fixture(scope="session")
def token_admin(client, usuario_admin):
    """Token JWT de acceso del administrador."""
    res = client.post(
        "/auth/login",
        data={"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert res.status_code == 200, f"Login admin falló: {res.text}"
    return res.json()["access_token"]


@pytest.fixture(scope="session")
def producto_prueba(client, token_admin):
    """Crea un producto de prueba como admin y lo devuelve."""
    headers = {"Authorization": f"Bearer {token_admin}"}
    res = client.post(
        "/productos",
        json={
            "nombre": "Sticker Test Pytest",
            "descripcion": "Sticker de prueba creado por conftest",
            "precio_final": 1200.00,
            "cuotas_cantidad": 1,
            "cuotas_valor": 1200.00,
            "garantia_meses": 3,
            "stock": 10,
            "categoria": "Testing",
        },
        headers=headers,
    )
    assert res.status_code == 201, f"Creación de producto de prueba falló: {res.text}"
    return res.json()
