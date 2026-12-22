"""
Autorización por dueño del recurso: órdenes, usuarios, notificaciones e imágenes.

Todos los roles de prueba tienen acceso completo a las páginas (ver conftest),
así que estos tests verifican la segunda capa: que el recurso sea del usuario.
"""
from io import BytesIO

import pytest

HISTORY_QUERY = "page=1&per_page=10&start_date=2020-01-01T00:00:00&end_date=2030-01-01T00:00:00"


# ---------- órdenes ----------

def test_cliente_ve_su_orden_pero_no_la_de_otro(client, data, login):
    headers = login("ana@test.com")

    assert client.get(f"/orders/{data['order_a']}", headers=headers).status_code == 200
    assert client.get(f"/orders/{data['order_b']}", headers=headers).status_code == 403


def test_admin_de_tienda_no_ve_ordenes_de_otra_tienda(client, data, login):
    headers = login("tienda1@test.com")

    assert client.get(f"/orders/{data['order_b']}", headers=headers).status_code == 403


def test_dev_admin_ve_cualquier_orden(client, data, login):
    headers = login("dev@test.com")

    assert client.get(f"/orders/{data['order_b']}", headers=headers).status_code == 200


def test_historial_de_cliente_solo_el_propio(client, data, login):
    headers = login("ana@test.com")

    own = client.get(f"/orders/customer-history/{data['customer_a']}?{HISTORY_QUERY}", headers=headers)
    other = client.get(f"/orders/customer-history/{data['customer_b']}?{HISTORY_QUERY}", headers=headers)

    assert own.status_code == 200
    assert other.status_code == 403


@pytest.mark.parametrize("path, query", [
    ("/orders/in-progress/{store}", "page=1&per_page=10"),
    ("/orders/store-history/{store}", HISTORY_QUERY),
])
def test_listados_por_tienda_solo_de_tiendas_propias(client, data, login, path, query):
    headers = login("tienda1@test.com")

    own = client.get(path.format(store=data["store1"]) + f"?{query}", headers=headers)
    other = client.get(path.format(store=data["store2"]) + f"?{query}", headers=headers)

    assert own.status_code == 200
    assert other.status_code == 403


def test_cliente_no_cambia_el_estado_de_una_orden(client, data, login):
    response = client.patch(f"/orders/{data['order_a']}", json={"status": "accepted"}, headers=login("ana@test.com"))

    assert response.status_code == 403


# ---------- usuarios ----------

def test_cliente_no_puede_volverse_dev_admin(client, data, login):
    payload = {"role": str(data["roles"]["dev-admin"]), "apps": ["web"]}

    response = client.patch(f"/users/{data['customer_a']}", json=payload, headers=login("ana@test.com"))

    assert response.status_code == 403
    assert data["db"].users.find_one({"_id": data["customer_a"]})["role"] == data["roles"]["customer"]


def test_perfil_no_expone_campos_privados(client, data, login, sent_emails):
    client.post("/auth/send-verification-code", json={"email": "ana@test.com"})  # crea el hash del código

    profile = client.get("/users/my-profile", headers=login("ana@test.com")).get_json()["result"]

    for field in ("password", "verification_code_hash", "email_verification_token"):
        assert field not in profile


# ---------- notificaciones ----------

def test_no_se_registra_un_dispositivo_a_nombre_de_otro(client, data, login):
    payload = {"token": "fcm-ajeno", "user_id": str(data["customer_b"])}

    response = client.post("/subscribe", json=payload, headers=login("ana@test.com"))

    assert response.status_code == 403


def test_registro_de_dispositivo_usa_el_usuario_del_token(client, data, login):
    response = client.post("/subscribe", json={"token": "fcm-propio"}, headers=login("ana@test.com"))

    assert response.status_code == 201
    assert data["db"].fcmtoken.find_one({"token": "fcm-propio"})["user_id"] == str(data["customer_a"])


# ---------- imágenes ----------

def upload(client, headers, name, content, filename, content_type):
    return client.patch(
        f"/images/{name}",
        data={"image_file": (BytesIO(content), filename, content_type)},
        headers=headers,
        content_type="multipart/form-data",
    )


def test_cliente_no_puede_subir_imagenes(client, login):
    response = upload(client, login("ana@test.com"), "logo.png", b"\x89PNG", "x.png", "image/png")

    assert response.status_code == 403


def test_solo_se_aceptan_imagenes(client, login):
    response = upload(client, login("tienda1@test.com"), "evil.png", b"<html>", "x.html", "text/html")

    assert response.status_code == 422


def test_nombre_de_imagen_inseguro(client, login):
    response = upload(client, login("tienda1@test.com"), "..%2Fadmin.png", b"\x89PNG", "x.png", "image/png")

    assert response.status_code in (404, 422)
