"""Seguridad de autenticación: login, código de verificación y recuperación de contraseña."""
import jwt
import mongomock
from werkzeug.security import check_password_hash


def request_code(client, sent_emails, email="ana@test.com"):
    """Pide un código de verificación y retorna el código enviado por correo."""
    client.post("/auth/send-verification-code", json={"email": email})
    return sent_emails[-1][1]["code"]


def verify(client, code, email="ana@test.com"):
    return client.post("/auth/verify-code", json={"email": email, "code": code})


def other_code(code):
    """Un código distinto al correcto."""
    return "0000" if code != "0000" else "1111"


# ---------- código de verificación ----------

def test_el_codigo_se_guarda_solo_como_hash(client, data, sent_emails):
    code = request_code(client, sent_emails)
    user = data["db"].users.find_one({"_id": data["customer_a"]})

    assert "verification_code" not in user
    assert check_password_hash(user["verification_code_hash"], code)


def test_no_se_puede_reenviar_antes_de_60_segundos(client, data, sent_emails):
    request_code(client, sent_emails)

    response = client.post("/auth/send-verification-code", json={"email": "ana@test.com"})

    assert response.status_code == 429


def test_bloqueo_tras_5_intentos_fallidos(client, data, sent_emails):
    code = request_code(client, sent_emails)

    statuses = [verify(client, other_code(code)).status_code for _ in range(5)]

    assert statuses == [400] * 5
    # Bloqueada: ni el código correcto funciona
    assert verify(client, code).status_code == 429


def test_codigo_correcto_es_de_un_solo_uso(client, data, sent_emails):
    code = request_code(client, sent_emails)

    first = verify(client, code)
    second = verify(client, code)

    assert first.status_code == 200 and first.get_json()["token"]
    assert second.status_code == 400


def test_correo_inexistente_responde_igual(client, data, sent_emails):
    existing = client.post("/auth/send-verification-code", json={"email": "ana@test.com"})
    missing = client.post("/auth/send-verification-code", json={"email": "noexiste@test.com"})

    assert existing.status_code == missing.status_code == 200
    assert existing.get_json() == missing.get_json()


# ---------- token de cambio de contraseña ----------

def test_token_de_reseteo_solo_sirve_para_cambiar_la_contrasena(client, data, sent_emails, login):
    token = verify(client, request_code(client, sent_emails)).get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/users/my-profile", headers=headers).status_code == 403

    response = client.post("/auth/reset-password", json={"password": "Nueva123!", "repeat_password": "Nueva123!"}, headers=headers)
    assert response.status_code == 200
    assert login("ana@test.com", "Nueva123!") is not None


def test_token_normal_no_puede_cambiar_la_contrasena(client, login):
    headers = login("ana@test.com")

    response = client.post("/auth/reset-password", json={"password": "Otra123!", "repeat_password": "Otra123!"}, headers=headers)

    assert response.status_code == 403


# ---------- recuperación de contraseña ----------

def test_recuperar_contrasena_no_la_cambia(client, data, sent_emails):
    before = data["db"].users.find_one({"_id": data["customer_b"]})["password"]

    response = client.post("/auth/recovery-password", json={"email": "beto@test.com"})

    assert response.status_code == 200
    assert data["db"].users.find_one({"_id": data["customer_b"]})["password"] == before
    assert "access_token=" in sent_emails[-1][1]["resetPasswordUrl"]


def test_recuperar_con_correo_inexistente_responde_igual(client, data, sent_emails):
    existing = client.post("/auth/recovery-password", json={"email": "beto@test.com"})
    missing = client.post("/auth/recovery-password", json={"email": "noexiste@test.com"})

    assert missing.status_code == 200
    assert existing.get_json() == missing.get_json()


# ---------- login ----------

def test_usuario_borrado_no_inicia_sesion(login):
    assert login("borrado@test.com") is None


def test_login_no_revela_si_el_correo_existe(client, data):
    missing = client.post("/auth/login", json={"email": "noexiste@test.com", "password": "x", "app": "mobile"})
    wrong = client.post("/auth/login", json={"email": "ana@test.com", "password": "mala", "app": "mobile"})

    assert missing.status_code == wrong.status_code == 401
    assert missing.get_json() == wrong.get_json()


def test_el_token_de_dev_admin_expira(login):
    token = login("dev@test.com")["Authorization"].removeprefix("Bearer ")

    claims = jwt.decode(token, options={"verify_signature": False})

    assert "exp" in claims


# ---------- registro ----------

class FakeSession:
    """Sesión falsa: mongomock no soporta transacciones."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def start_transaction(self):
        return self

    def abort_transaction(self):
        pass

    def commit_transaction(self):
        pass


def test_registro_crea_cliente_sin_tiendas_aunque_las_pida(client, data, sent_emails, monkeypatch):
    db = data["db"]
    monkeypatch.setattr(db.client, "start_session", lambda: FakeSession())
    original_insert = mongomock.collection.Collection.insert_one
    monkeypatch.setattr(mongomock.collection.Collection, "insert_one",
                        lambda self, doc, session=None: original_insert(self, doc))
    store_id = str(data["store1"])

    response = client.post("/auth/register", json={
        "email": "nuevo@test.com", "password": "Secret123!", "repeat_password": "Secret123!",
        "first_name": "Nuevo", "last_name": "Cliente", "phone": "+50211111111",
        "apps": ["mobile"], "stores": [store_id],
    })

    assert response.status_code == 201
    user = db.users.find_one({"email": "nuevo@test.com"})
    assert user["stores"] == []
    assert user["role"] == db.roles.find_one({"key": "customer"})["_id"]
