"""
Suite de tests de integración usando SQLite en memoria.
Verifica todos los endpoints principales sin tocar bases de datos reales.
"""
import pytest


# ═══════════════════════════════════════════════════════════════════════════════
# 1. HEALTH CHECK
# ═══════════════════════════════════════════════════════════════════════════════

class TestSalud:
    def test_salud_responde_ok(self, client):
        """GET /salud → 200 con estado y base ok."""
        res = client.get("/salud")
        assert res.status_code == 200
        data = res.json()
        assert data["estado"] == "ok"
        assert data["base"] == "ok"

    def test_root_online(self, client):
        """GET / → 200 con status online y mención normativa."""
        res = client.get("/")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "online"
        assert "Ley 24.240" in data["normativa"]


# ═══════════════════════════════════════════════════════════════════════════════
# 2. AUTENTICACIÓN — REGISTRO Y LOGIN
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuth:
    def test_registro_sin_consentimiento_falla_422(self, client):
        """Registro sin acepto_tratamiento=True → 422 Unprocessable."""
        res = client.post(
            "/auth/register",
            json={
                "nombre": "Sin Consentimiento",
                "email": "sin@consentimiento.com",
                "password": "Password123!",
                "acepto_tratamiento": False,
            },
        )
        assert res.status_code == 422

    def test_registro_exitoso_devuelve_201(self, client):
        """Registro válido → 201 con datos del usuario sin contraseña."""
        res = client.post(
            "/auth/register",
            json={
                "nombre": "Usuario Nuevo",
                "email": "nuevo@ejemplo.com",
                "password": "Password123!",
                "acepto_tratamiento": True,
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["email"] == "nuevo@ejemplo.com"
        assert data["acepto_tratamiento"] is True
        assert "password" not in data
        assert "hashed_password" not in data

    def test_registro_duplicado_falla_400(self, client):
        """Registro con email duplicado → 400."""
        payload = {
            "nombre": "Duplicado",
            "email": "duplicado@ejemplo.com",
            "password": "Password123!",
            "acepto_tratamiento": True,
        }
        client.post("/auth/register", json=payload)  # primera vez
        res = client.post("/auth/register", json=payload)  # duplicado
        assert res.status_code == 400

    def test_login_exitoso_devuelve_tokens(self, client, usuario_cliente):
        """Login válido → 200 con access_token, refresh_token y token_type bearer."""
        from tests.conftest import CLIENTE_EMAIL, CLIENTE_PASSWORD
        res = client.post(
            "/auth/login",
            data={"username": CLIENTE_EMAIL, "password": CLIENTE_PASSWORD},
        )
        assert res.status_code == 200
        data = res.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_login_clave_incorrecta_falla_401(self, client, usuario_cliente):
        """Login con contraseña incorrecta → 401."""
        from tests.conftest import CLIENTE_EMAIL
        res = client.post(
            "/auth/login",
            data={"username": CLIENTE_EMAIL, "password": "ClaveIncorrecta!"},
        )
        assert res.status_code == 401

    def test_perfil_me_autenticado(self, client, token_cliente):
        """GET /auth/me con token válido → 200 con email correcto."""
        from tests.conftest import CLIENTE_EMAIL
        res = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 200
        assert res.json()["email"] == CLIENTE_EMAIL

    def test_perfil_me_sin_token_falla_401(self, client):
        """GET /auth/me sin token → 401."""
        res = client.get("/auth/me")
        assert res.status_code == 401

    def test_refresh_token_genera_nuevo_access(self, client, usuario_cliente):
        """POST /auth/refresh con refresh_token válido → 200 con nuevo access_token."""
        from tests.conftest import CLIENTE_EMAIL, CLIENTE_PASSWORD
        login = client.post(
            "/auth/login",
            data={"username": CLIENTE_EMAIL, "password": CLIENTE_PASSWORD},
        )
        refresh_token = login.json()["refresh_token"]
        res = client.post("/auth/refresh", json={"refresh_token": refresh_token})
        assert res.status_code == 200
        assert "access_token" in res.json()

    def test_registro_con_admin_secret_asigna_rol_admin(self, client):
        """Registro con admin_secret válido → rol=admin."""
        res = client.post(
            "/auth/register",
            json={
                "nombre": "Super Admin",
                "email": "superadmin@ejemplo.com",
                "password": "Password123!",
                "acepto_tratamiento": True,
                "admin_secret": "STICKER_ADMIN_2026",
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["rol"] == "admin"
        assert data["is_admin"] is True

    def test_registro_con_admin_secret_incorrecto_es_customer(self, client):
        """Registro con admin_secret incorrecto → rol=customer."""
        res = client.post(
            "/auth/register",
            json={
                "nombre": "No Admin",
                "email": "noadmin@ejemplo.com",
                "password": "Password123!",
                "acepto_tratamiento": True,
                "admin_secret": "CLAVE_INVALIDA",
            },
        )
        assert res.status_code == 201
        assert res.json()["rol"] == "customer"


# ═══════════════════════════════════════════════════════════════════════════════
# 3. PRODUCTOS — LISTADO Y RBAC
# ═══════════════════════════════════════════════════════════════════════════════

class TestProductos:
    def test_listado_publico_devuelve_200(self, client, producto_prueba):
        """GET /productos es público y devuelve lista con el producto creado."""
        res = client.get("/productos")
        assert res.status_code == 200
        ids = [p["id"] for p in res.json()]
        assert producto_prueba["id"] in ids

    def test_detalle_producto_por_id(self, client, producto_prueba):
        """GET /productos/{id} devuelve el producto correcto."""
        pid = producto_prueba["id"]
        res = client.get(f"/productos/{pid}")
        assert res.status_code == 200
        assert res.json()["id"] == pid
        assert res.json()["nombre"] == producto_prueba["nombre"]

    def test_detalle_producto_inexistente_404(self, client):
        """GET /productos/999999 → 404."""
        res = client.get("/productos/999999")
        assert res.status_code == 404

    def test_crear_producto_como_cliente_falla_403(self, client, token_cliente):
        """POST /productos como customer → 403 Forbidden."""
        res = client.post(
            "/productos",
            json={
                "nombre": "Producto Intruso",
                "precio_final": 500.0,
                "stock": 1,
                "cuotas_cantidad": 1,
                "cuotas_valor": 500.0,
                "garantia_meses": 3,
            },
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 403

    def test_crear_producto_como_admin_devuelve_201(self, client, token_admin):
        """POST /productos como admin → 201 con datos del producto."""
        res = client.post(
            "/productos",
            json={
                "nombre": "Producto Admin Creado",
                "precio_final": 2500.00,
                "stock": 5,
                "cuotas_cantidad": 1,
                "cuotas_valor": 2500.00,
                "garantia_meses": 6,
            },
            headers={"Authorization": f"Bearer {token_admin}"},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["nombre"] == "Producto Admin Creado"
        assert data["id"] is not None

    def test_actualizar_producto_como_admin(self, client, token_admin, producto_prueba):
        """PUT /productos/{id} como admin → 200 con nombre actualizado."""
        pid = producto_prueba["id"]
        res = client.put(
            f"/productos/{pid}",
            json={
                "nombre": "Sticker Test Pytest Editado",
                "precio_final": 1500.00,
                "stock": 10,
                "cuotas_cantidad": 1,
                "cuotas_valor": 1500.00,
                "garantia_meses": 3,
            },
            headers={"Authorization": f"Bearer {token_admin}"},
        )
        assert res.status_code == 200
        assert res.json()["nombre"] == "Sticker Test Pytest Editado"

    def test_actualizar_producto_como_cliente_falla_403(self, client, token_cliente, producto_prueba):
        """PUT /productos/{id} como customer → 403."""
        pid = producto_prueba["id"]
        res = client.put(
            f"/productos/{pid}",
            json={"nombre": "Intento Ilegal"},
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 403

    def test_filtro_por_categoria(self, client, producto_prueba):
        """GET /productos?categoria=Testing devuelve el producto de prueba."""
        res = client.get("/productos?categoria=Testing")
        assert res.status_code == 200
        assert any(p["id"] == producto_prueba["id"] for p in res.json())


# ═══════════════════════════════════════════════════════════════════════════════
# 4. PEDIDOS — CHECKOUT, STOCK Y REVOCACIÓN
# ═══════════════════════════════════════════════════════════════════════════════

class TestPedidos:
    def test_crear_pedido_autenticado_201(self, client, token_cliente, producto_prueba):
        """POST /pedidos con producto válido → 201 y descuenta stock."""
        pid = producto_prueba["id"]
        stock_antes = client.get(f"/productos/{pid}").json()["stock"]

        res = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["estado"] == "pendiente"
        assert float(data["total"]) > 0
        assert len(data["items"]) == 1

        # Verificar que el stock bajó
        stock_despues = client.get(f"/productos/{pid}").json()["stock"]
        assert stock_despues == stock_antes - 1

    def test_crear_pedido_sin_autenticar_401(self, client, producto_prueba):
        """POST /pedidos sin token → 401."""
        pid = producto_prueba["id"]
        res = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
        )
        assert res.status_code == 401

    def test_crear_pedido_sin_stock_suficiente_400(self, client, token_admin, token_cliente):
        """POST /pedidos con más cantidad que stock → 400."""
        # Crear producto con stock 1
        prod = client.post(
            "/productos",
            json={
                "nombre": "Producto Stock Escaso",
                "precio_final": 999.00,
                "stock": 1,
                "cuotas_cantidad": 1,
                "cuotas_valor": 999.00,
                "garantia_meses": 3,
            },
            headers={"Authorization": f"Bearer {token_admin}"},
        ).json()
        pid = prod["id"]

        # Pedir 999 unidades (más que el stock)
        res = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 999}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code in (400, 409)

    def test_crear_pedido_producto_inexistente_404(self, client, token_cliente):
        """POST /pedidos con producto_id inexistente → 404 o 400."""
        res = client.post(
            "/pedidos",
            json={"items": [{"producto_id": 999999, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code in (400, 404)

    def test_mis_pedidos_cliente(self, client, token_cliente):
        """GET /pedidos devuelve al menos un pedido para el cliente."""
        res = client.get(
            "/pedidos",
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 200
        assert isinstance(res.json(), list)
        assert len(res.json()) >= 1

    def test_admin_ve_todos_los_pedidos(self, client, token_admin):
        """GET /pedidos como admin devuelve todos los pedidos con datos del comprador."""
        res = client.get(
            "/pedidos",
            headers={"Authorization": f"Bearer {token_admin}"},
        )
        assert res.status_code == 200
        pedidos = res.json()
        assert len(pedidos) >= 1
        # El admin debe recibir datos del comprador
        primer = pedidos[0]
        assert "comprador" in primer or "usuario" in primer

    def test_detalle_pedido_propio(self, client, token_cliente):
        """GET /pedidos/{id} → el cliente puede ver su propio pedido."""
        pedidos = client.get(
            "/pedidos",
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedidos[0]["id"]
        res = client.get(
            f"/pedidos/{pedido_id}",
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 200
        assert res.json()["id"] == pedido_id

    def test_cambiar_estado_pedido_como_admin(self, client, token_admin, token_cliente, producto_prueba):
        """PUT /pedidos/{id}/estado como admin → 200 con nuevo estado."""
        pid = producto_prueba["id"]
        pedido = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedido["id"]

        res = client.put(
            f"/pedidos/{pedido_id}/estado",
            json={"nuevo_estado": "aceptado"},
            headers={"Authorization": f"Bearer {token_admin}"},
        )
        assert res.status_code == 200
        assert res.json()["estado"] == "aceptado"

    def test_cambiar_estado_pedido_como_cliente_falla_403(self, client, token_cliente, token_admin, producto_prueba):
        """PUT /pedidos/{id}/estado como customer → 403."""
        pid = producto_prueba["id"]
        pedido = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedido["id"]

        res = client.put(
            f"/pedidos/{pedido_id}/estado",
            json={"nuevo_estado": "aceptado"},
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 403

    def test_cambiar_estado_invalido_422(self, client, token_admin, token_cliente, producto_prueba):
        """PUT /pedidos/{id}/estado con estado inválido → 422."""
        pid = producto_prueba["id"]
        pedido = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedido["id"]

        res = client.put(
            f"/pedidos/{pedido_id}/estado",
            json={"nuevo_estado": "estado_magico_invalido"},
            headers={"Authorization": f"Bearer {token_admin}"},
        )
        assert res.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# 5. REVOCACIÓN / BOTÓN DE ARREPENTIMIENTO
# ═══════════════════════════════════════════════════════════════════════════════

class TestRevocacion:
    def test_revocar_pedido_propio_201(self, client, token_cliente, producto_prueba):
        """POST /pedidos/{id}/revocacion → 201 con código de solicitud."""
        pid = producto_prueba["id"]
        pedido = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedido["id"]

        res = client.post(
            f"/pedidos/{pedido_id}/revocacion",
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["mensaje"] == "Solicitud de revocación procesada"
        assert data["estado"] == "cancelado"
        assert data["codigo_solicitud"].startswith("REV-")

    def test_revocar_pedido_ya_revocado_400(self, client, token_cliente, producto_prueba):
        """POST /pedidos/{id}/revocacion dos veces → segunda vez 400."""
        pid = producto_prueba["id"]
        pedido = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedido["id"]

        client.post(
            f"/pedidos/{pedido_id}/revocacion",
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        # Segunda revocación del mismo pedido
        res = client.post(
            f"/pedidos/{pedido_id}/revocacion",
            headers={"Authorization": f"Bearer {token_cliente}"},
        )
        assert res.status_code in (400, 409)

    def test_revocar_sin_autenticar_401(self, client, token_cliente, token_admin, producto_prueba):
        """POST /pedidos/{id}/revocacion sin token → 401."""
        pid = producto_prueba["id"]
        pedido = client.post(
            "/pedidos",
            json={"items": [{"producto_id": pid, "cantidad": 1}]},
            headers={"Authorization": f"Bearer {token_cliente}"},
        ).json()
        pedido_id = pedido["id"]

        res = client.post(f"/pedidos/{pedido_id}/revocacion")
        assert res.status_code == 401
