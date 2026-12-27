from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import jwt_required

from app import mongo
from app.schemas.dashboard import DashboardSummaryRequestSchema
from app.utils.datetime import as_utc, local_day_start, now
from app.utils.decorators import validate_access
from app.utils.permissions import can_access_store, get_current_user, is_dev_admin, is_platform_admin
from app.utils.response import format_response
from . import api_bp

ORDER_STATUSES = ["pending", "accepted", "ready_to_pick_up", "completed", "cancelled", "rejected"]
PENDING_ORDERS_LIMIT = 10
LATEST_RATINGS_LIMIT = 5


@api_bp.route("/dashboard/summary")
class DashboardSummary(MethodView):
    """
    Resumen para la página de inicio del admin.
    """

    decorators = [jwt_required()]

    @validate_access("/orders", "read")
    @api_bp.arguments(DashboardSummaryRequestSchema, location="query")
    def get(self, filters: dict):
        """
        Resumen de operación de las tiendas del usuario.

        - **today** y **week** (últimos 7 días, hora local): pedidos por estado,
          total de pedidos, ventas (solo pedidos completados) y ticket promedio.
        - **pending_orders**: pedidos pendientes de aceptar, el más antiguo primero.
        - **ratings**: calificación promedio, cantidad y últimas reseñas.
        - **stores**: tiendas que el usuario puede elegir en el filtro.
        - **system**: solo para dev-admin (usuarios nuevos, tiendas y cupones vigentes).

        store-admin solo ve sus tiendas; dev-admin y stores-admin ven todas.
        Un usuario sin tiendas asignadas (por ejemplo un cliente) recibe 403.

        Ejemplo de respuesta (resumido):
            {
                "code": 200,
                "result": {
                    "today": {"orders_by_status": {"pending": 2, ...}, "orders_count": 5,
                              "sales_total": 48.5, "completed_count": 2, "avg_ticket": 24.25},
                    "week": {...},
                    "pending_orders": [{"_id": "...", "order_number": 7, "total": 12.0, ...}],
                    "ratings": {"average": 4.5, "count": 12, "latest": [...]},
                    "stores": [{"_id": "...", "name": "SIT Demo Zona 10"}]
                }
            }
        """
        user = get_current_user()
        all_stores = is_platform_admin(user)
        if not all_stores and not user.get("stores"):
            return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

        store_id = filters.get("store_id")
        if store_id and not can_access_store(user, store_id):
            return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

        # Tiendas que entran en el resumen: la elegida, o todas las del usuario
        if store_id:
            store_ids = [ObjectId(store_id)]
        elif all_stores:
            store_ids = None  # sin filtro: todas las tiendas
        else:
            store_ids = [ObjectId(s) for s in user["stores"]]

        result = {
            "today": period_stats(store_ids, local_day_start()),
            "week": period_stats(store_ids, local_day_start(days_ago=6)),
            "pending_orders": pending_orders(store_ids),
            "ratings": ratings_summary(store_ids),
            "stores": user_stores(user, all_stores),
        }
        if is_dev_admin(user):
            result["system"] = system_summary()

        return format_response(200, result, "Dashboard summary retrieved successfully")


def store_filter(store_ids, field="store"):
    """Filtro de Mongo por tiendas (vacío si el usuario ve todas)."""
    return {} if store_ids is None else {field: {"$in": store_ids}}


def period_stats(store_ids, since):
    """Cuenta los pedidos por estado desde `since` y calcula las ventas de los completados."""
    pipeline = [
        {"$match": {**store_filter(store_ids), "created_at": {"$gte": since}}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}, "total": {"$sum": "$total"}}},
    ]
    by_status = {status: 0 for status in ORDER_STATUSES}
    sales_total = 0.0
    for row in mongo.db.orders.aggregate(pipeline):
        by_status[row["_id"]] = row["count"]
        if row["_id"] == "completed":
            sales_total = float(row["total"] or 0)

    completed = by_status["completed"]
    return {
        "orders_by_status": by_status,
        "orders_count": sum(by_status.values()),
        "sales_total": round(sales_total, 2),
        "completed_count": completed,
        "avg_ticket": round(sales_total / completed, 2) if completed else 0,
    }


def pending_orders(store_ids):
    """Pedidos que esperan ser aceptados, el más antiguo primero."""
    orders = mongo.db.orders.find(
        {**store_filter(store_ids), "status": "pending"},
        {"order_number": 1, "total": 1, "created_at": 1, "order_type": 1, "customer.name": 1, "store": 1},
    ).sort("created_at", 1).limit(PENDING_ORDERS_LIMIT)

    store_names = {s["_id"]: s["name"] for s in mongo.db.stores.find({}, {"name": 1})}
    return [{
        "_id": str(order["_id"]),
        "order_number": order.get("order_number"),
        "total": order.get("total", 0),
        "order_type": order.get("order_type"),
        "customer_name": order.get("customer", {}).get("name", ""),
        "store_name": store_names.get(order.get("store"), ""),
        "created_at": iso(order.get("created_at")),
    } for order in orders]


def ratings_summary(store_ids):
    """Promedio, cantidad y últimas reseñas de las tiendas."""
    match = {**store_filter(store_ids, "store._id"), "_deleted": {"$ne": True}}
    stats = list(mongo.db.ratings.aggregate([
        {"$match": match},
        {"$group": {"_id": None, "average": {"$avg": "$rating"}, "count": {"$sum": 1}}},
    ]))
    latest = mongo.db.ratings.find(match).sort("created_at", -1).limit(LATEST_RATINGS_LIMIT)
    return {
        "average": round(stats[0]["average"], 1) if stats and stats[0]["average"] else 0,
        "count": stats[0]["count"] if stats else 0,
        "latest": [{
            "_id": str(r["_id"]),
            "rating": r.get("rating"),
            "comment": r.get("comment"),
            "customer_name": f'{r.get("customer", {}).get("first_name", "")} {r.get("customer", {}).get("last_name", "")}'.strip(),
            "store_name": r.get("store", {}).get("name", ""),
            "created_at": iso(r.get("created_at")),
        } for r in latest],
    }


def user_stores(user, all_stores):
    """Tiendas para el filtro del panel: todas, o solo las asignadas al usuario."""
    query = {"_deleted": {"$ne": True}}
    if not all_stores:
        query["_id"] = {"$in": [ObjectId(s) for s in user["stores"]]}
    return [{"_id": str(s["_id"]), "name": s.get("name", "")} for s in mongo.db.stores.find(query, {"name": 1}).sort("name", 1)]


def system_summary():
    """Datos generales del sistema (solo dev-admin)."""
    today = now()
    stores = {"_deleted": {"$ne": True}}
    coupons = mongo.db.coupons.find({
        "_deleted": {"$ne": True},
        "enabled": True,
        "start_date": {"$lte": today},
        "end_date": {"$gte": today},
    }, {"code": 1, "max_uses": 1, "end_date": 1}).sort("end_date", 1)
    return {
        "new_users_week": mongo.db.users.count_documents({
            "_deleted": {"$ne": True}, "created_at": {"$gte": local_day_start(days_ago=6)},
        }),
        "stores_enabled": mongo.db.stores.count_documents({**stores, "enabled": True}),
        "stores_disabled": mongo.db.stores.count_documents({**stores, "enabled": {"$ne": True}}),
        "active_coupons": [{
            "_id": str(c["_id"]),
            "code": c.get("code"),
            "max_uses": c.get("max_uses"),
            "end_date": iso(c.get("end_date")),
        } for c in coupons],
    }


def iso(value):
    """Fecha de Mongo como texto ISO en UTC (o None)."""
    value = as_utc(value)
    return value.isoformat() if value else None
