"""
Configuración común de los tests.

La app se crea al importar `app`, así que antes de importarla se reemplaza:
- MongoDB por una base en memoria (mongomock).
- Firebase por un doble que no hace nada.
- El envío de correos por una función que solo los guarda en una lista.

Así los tests corren sin internet, sin Atlas y sin credenciales reales.
"""
import os
import sys
from unittest import mock

import mongomock
import pytest
from bson import ObjectId
from werkzeug.security import generate_password_hash

os.environ.update({
    "ENV": "PRODUCTION",  # evita cargar el .env local
    "JWT_SECRET_KEY": "test-jwt-secret-with-enough-length-1234",
    "SECRET_KEY": "test-secret",
    "CUSTOMER_KEY": "customer",
    "API_URL": "http://api.test",
    "RESET_PASSWORD_URL": "http://admin.test/reset-password",
})

mongo_client = mongomock.MongoClient()
test_db = mongo_client.marketplace_test


def _fake_init_app(self, app, *args, **kwargs):
    """Conecta Flask-PyMongo a la base en memoria."""
    self.cx = mongo_client
    self.db = test_db


with mock.patch("flask_pymongo.PyMongo.init_app", _fake_init_app), \
     mock.patch("firebase_admin.credentials.Certificate"), \
     mock.patch("firebase_admin.initialize_app"):
    import app as app_package

PASSWORD = "Secret123!"


@pytest.fixture
def sent_emails(monkeypatch):
    """Lista de correos 'enviados' durante el test: (email, contenido)."""
    emails = []

    def fake_send_email(email, subject, content, template):
        emails.append((email, dict(content)))
        return 202

    monkeypatch.setattr(sys.modules["app.auth.routes"], "send_email", fake_send_email)
    return emails


@pytest.fixture(autouse=True)
def no_push_notifications(monkeypatch):
    """Evita llamadas reales a Firebase Cloud Messaging."""
    monkeypatch.setattr(sys.modules["app.api.notifications"], "messaging", mock.MagicMock())


@pytest.fixture
def client():
    return app_package.app.test_client()


@pytest.fixture
def data():
    """
    Carga datos de prueba en una base limpia y los retorna:
    roles, dos tiendas, dos clientes, un admin de tienda, un dev-admin y una orden por cliente.
    """
    for name in test_db.list_collection_names():
        test_db.drop_collection(name)

    # Todos los roles tienen acceso completo a las páginas: así se prueba que la
    # protección por dueño funciona aunque el permiso de página sea amplio.
    pages = [test_db.pages.insert_one({"pattern": p}).inserted_id for p in ("/orders", "/users", "/profile")]
    full_access = [{"_id": str(page_id), "resources": {"all": "all"}} for page_id in pages]
    roles = {
        name: test_db.roles.insert_one({"name": name, "key": name, "pages": full_access}).inserted_id
        for name in ("customer", "dev-admin", "store-admin")
    }

    store1, store2 = ObjectId(), ObjectId()

    def make_user(email, role, stores=(), deleted=False):
        return test_db.users.insert_one({
            "email": email,
            "password": generate_password_hash(PASSWORD),
            "role": roles[role],
            "first_name": email.split("@")[0],
            "last_name": "Test",
            "phone": "12345678",
            "apps": ["web", "mobile"],
            "stores": list(stores),
            "enabled": True,
            "_deleted": deleted,
        }).inserted_id

    customer_a = make_user("ana@test.com", "customer")
    customer_b = make_user("beto@test.com", "customer")
    make_user("tienda1@test.com", "store-admin", [store1])
    make_user("dev@test.com", "dev-admin")
    make_user("borrado@test.com", "customer", deleted=True)

    return {
        "db": test_db,
        "roles": roles,
        "store1": store1,
        "store2": store2,
        "customer_a": customer_a,
        "customer_b": customer_b,
        "order_a": test_db.orders.insert_one({"customer": {"_id": customer_a}, "store": store1, "status": "pending"}).inserted_id,
        "order_b": test_db.orders.insert_one({"customer": {"_id": customer_b}, "store": store2, "status": "pending"}).inserted_id,
    }


@pytest.fixture
def login(client, data):
    """Inicia sesión y retorna el header Authorization (o None si falla)."""

    def _login(email, password=PASSWORD, app_name="mobile"):
        response = client.post("/auth/login", json={"email": email, "password": password, "app": app_name})
        if response.status_code != 200:
            return None
        return {"Authorization": f"Bearer {response.get_json()['access_token']}"}

    return _login
