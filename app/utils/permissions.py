"""
Reglas de autorización por dueño del recurso.

`validate_access` solo revisa si el rol puede usar una página (read, update...).
Este módulo responde la otra pregunta: ¿el recurso pertenece al usuario?
Por ejemplo, un cliente puede leer órdenes, pero solo las suyas.
"""
from bson import ObjectId
from flask_jwt_extended import get_jwt_identity

from app import mongo

# Roles con acceso a todas las tiendas
DEV_ADMIN_ROLE = "dev-admin"
STORES_ADMIN_ROLE = "stores-admin"
PLATFORM_ADMIN_ROLES = (DEV_ADMIN_ROLE, STORES_ADMIN_ROLE)


def get_current_user() -> dict | None:
    """Retorna el usuario dueño del token actual (sin contraseña), o None si no existe."""
    return mongo.db.users.find_one(
        {"email": get_jwt_identity(), "_deleted": {"$ne": True}},
        {"password": 0},
    )


def get_role_name(user: dict) -> str:
    """Retorna el nombre del rol del usuario ('' si no tiene)."""
    role = mongo.db.roles.find_one({"_id": ObjectId(user.get("role"))}) if user.get("role") else None
    return role.get("name", "") if role else ""


def is_dev_admin(user: dict) -> bool:
    """True si el usuario administra el sistema completo."""
    return get_role_name(user) == DEV_ADMIN_ROLE


def is_platform_admin(user: dict) -> bool:
    """True si el usuario puede ver y operar todas las tiendas."""
    return get_role_name(user) in PLATFORM_ADMIN_ROLES


def can_access_store(user: dict, store_id) -> bool:
    """True si el usuario es admin de plataforma o la tienda está asignada a él."""
    if is_platform_admin(user):
        return True
    user_stores = {str(s) for s in user.get("stores", [])}
    return str(store_id) in user_stores


def can_access_order(user: dict, order: dict) -> bool:
    """True si la orden es del cliente o de una tienda que el usuario administra."""
    customer_id = order.get("customer", {}).get("_id")
    if customer_id is not None and str(customer_id) == str(user["_id"]):
        return True
    return can_access_store(user, order.get("store"))
