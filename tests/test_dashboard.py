"""
Resumen del panel de inicio (/dashboard/summary): conteos, ventas y permisos por tienda.
"""
from datetime import timedelta

from app.utils.datetime import now


def add_order(data, store, status, total, days_ago=0):
    data["db"].orders.insert_one({
        "store": data[store], "status": status, "total": total,
        "created_at": now() - timedelta(days=days_ago), "customer": {"name": "Cliente"},
    })


def summary(client, headers, query=""):
    return client.get(f"/dashboard/summary{query}", headers=headers)


def test_admin_de_tienda_solo_cuenta_su_tienda(client, data, login):
    add_order(data, "store1", "completed", 10)
    add_order(data, "store1", "completed", 20)
    add_order(data, "store1", "rejected", 99)
    add_order(data, "store2", "completed", 500)  # otra tienda: no cuenta

    response = summary(client, login("tienda1@test.com", app_name="web"))
    today = response.get_json()["result"]["today"]

    assert response.status_code == 200
    assert today["orders_by_status"]["completed"] == 2
    assert today["orders_by_status"]["rejected"] == 1
    assert today["sales_total"] == 30  # solo los completados
    assert today["avg_ticket"] == 15


def test_la_semana_no_incluye_pedidos_viejos(client, data, login):
    add_order(data, "store1", "completed", 10, days_ago=2)
    add_order(data, "store1", "completed", 10, days_ago=30)

    result = summary(client, login("tienda1@test.com", app_name="web")).get_json()["result"]

    assert result["week"]["completed_count"] == 1
    assert result["today"]["completed_count"] == 0


def test_pendientes_del_admin_de_tienda(client, data, login):
    # La fixture ya trae un pedido pendiente en cada tienda
    pending = summary(client, login("tienda1@test.com", app_name="web")).get_json()["result"]["pending_orders"]

    assert [p["_id"] for p in pending] == [str(data["order_a"])]


def test_admin_de_tienda_no_pide_otra_tienda(client, data, login):
    response = summary(client, login("tienda1@test.com", app_name="web"), f"?store_id={data['store2']}")

    assert response.status_code == 403


def test_cliente_no_tiene_panel(client, data, login):
    assert summary(client, login("ana@test.com")).status_code == 403


def test_dev_admin_ve_todo_y_datos_del_sistema(client, data, login):
    add_order(data, "store1", "completed", 10)
    add_order(data, "store2", "completed", 5)

    result = summary(client, login("dev@test.com", app_name="web")).get_json()["result"]

    assert result["today"]["sales_total"] == 15
    assert "system" in result


def test_admin_de_tienda_no_ve_datos_del_sistema(client, data, login):
    result = summary(client, login("tienda1@test.com", app_name="web")).get_json()["result"]

    assert "system" not in result
