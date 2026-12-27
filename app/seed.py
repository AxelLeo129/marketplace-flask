"""
Carga datos de demostración en una base MongoDB LOCAL.

BORRA todas las colecciones de la base antes de cargar, por eso solo funciona
si MONGO_URI apunta a localhost (nunca a Atlas).

Uso:
    poetry run python -m app.seed

Crea:
    - Páginas y permisos para cada rol (dev-admin, stores-admin, store-admin, customer).
    - Un usuario demo por rol: demo.<rol>@example.com con la contraseña DEMO_PASSWORD.
    - Dos tiendas en Ciudad de Guatemala con catálogo disponible todos los días.
    - Productos con acompañamientos, categorías, un banner y un cupón.
    - Pedidos y reseñas de ejemplo (para el panel de inicio del admin).
"""
from datetime import datetime, timedelta

from bson import ObjectId
from pymongo import GEOSPHERE, MongoClient
from werkzeug.security import generate_password_hash

from app.config import get_config
from app.utils.datetime import now
from app.utils.db import APPS_DATA, CONFIG_DATA
from app.utils.enums import OnboardingStep

DEMO_PASSWORD = "Demo1234!"
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

ALL = {"all": "all"}
READ = {"read": True}
READ_CREATE = {"read": True, "create": True}
READ_UPDATE = {"read": True, "update": True}
UPDATE = {"update": True}

# (pattern, nombre que usa el admin). Las de pattern que empieza con "/admin-"
# solo existen en el admin (el backend no las consulta).
PAGES = [
    ("/users", "Usuarios"),
    ("/roles", "Roles"),
    ("/pages", "Páginas"),
    ("/stores", "Tiendas"),
    ("/banners", "Banners"),
    ("/coupons", "Cupones"),
    ("/products", "Productos"),
    ("/orders", "Orders"),
    ("/store-categories", "Categorías"),
    ("/store-categories/catalogs", "Catálogos por categoría"),
    ("/store-categories/search", "Búsqueda por categoría"),
    ("/store-catalogs", "Catálogos"),
    ("/ratings", "Ratings"),
    ("/profile", "Perfil"),
    ("/config", "Configuración"),
    ("/admin-order-history", "OrderHistory"),
    ("/admin-order-ratings", "OrderRatings"),
    ("/admin-order-detail", "OrderDetail"),
]

# Permisos por rol: pattern -> recursos. dev-admin tiene todo.
ROLE_PERMISSIONS = {
    "stores-admin": {
        pattern: ALL for pattern, _ in PAGES if pattern not in ("/users", "/roles", "/pages")
    },
    "store-admin": {
        "/orders": READ_UPDATE,
        "/admin-order-history": READ,
        "/admin-order-ratings": READ,
        "/admin-order-detail": READ,
        "/stores": READ_UPDATE,
        "/products": ALL,
        "/store-catalogs": ALL,
        "/store-categories": READ,
        "/store-categories/catalogs": READ,
        "/banners": READ,
        "/ratings": READ,
        "/profile": READ,
        "/config": READ,
    },
    "customer": {
        "/stores": READ,
        "/products": READ,
        "/store-catalogs": READ,
        "/store-categories": READ,
        "/store-categories/catalogs": READ,
        "/store-categories/search": READ,
        "/orders": READ_CREATE,
        "/ratings": READ_CREATE,
        "/coupons": READ,
        "/banners": READ,
        "/config": READ,
        "/profile": READ,
        "/users": UPDATE,  # solo para avanzar el onboarding
    },
}

ROLE_DESCRIPTIONS = {
    "dev-admin": "Administra configuraciones del sistema",
    "stores-admin": "Acceso a administrar todas las tiendas",
    "store-admin": "Acceso a administrar una tienda específica",
    "customer": "Acceso a la aplicación móvil como cliente",
}


def ensure_local_database(uri: str) -> None:
    """Detiene el script si la base no es local, para no borrar datos reales."""
    if uri.startswith("mongodb+srv://") or not any(host in uri for host in ("localhost", "127.0.0.1")):
        raise SystemExit("❌ La seed solo corre contra un MongoDB local (MONGO_URI con localhost). No se tocó nada.")


def seed_roles(db, app_ids: dict) -> dict:
    """Crea páginas y roles. Retorna {nombre_rol: _id}."""
    page_ids = {}
    for pattern, name in PAGES:
        page_ids[pattern] = db.pages.insert_one({
            "pattern": pattern, "name": name, "app": app_ids["web"], "created_at": now(),
        }).inserted_id

    def role_pages(permissions: dict) -> list:
        names = dict(PAGES)
        return [{"_id": str(page_ids[p]), "name": names[p], "resources": res} for p, res in permissions.items()]

    customer_key = get_config().CUSTOMER_KEY or "customer"
    role_ids = {}
    for role_name, description in ROLE_DESCRIPTIONS.items():
        permissions = {p: ALL for p, _ in PAGES} if role_name == "dev-admin" else ROLE_PERMISSIONS[role_name]
        role_ids[role_name] = db.roles.insert_one({
            "name": role_name,
            "key": customer_key if role_name == "customer" else role_name,
            "description": description,
            "pages": role_pages(permissions),
            "all_stores": role_name in ("dev-admin", "stores-admin"),
            "updated_at": now(),
        }).inserted_id
    return role_ids


def seed_catalog(db, image_url: str):
    """Crea productos, dos tiendas con catálogo y categorías. Retorna (tiendas, productos)."""

    def option(name, price):
        return {"_id": ObjectId(), "name": name, "price": price}

    def product(name, description, price, sides=(), offer_price=None):
        return db.products.insert_one({
            "name": name,
            "description": description,
            "price": price,
            "has_offer": offer_price is not None,
            "sale_price": offer_price or 0,
            "is_new": True,
            "thumbnail": image_url,
            "sides": list(sides),
            "enabled": True,
            "_deleted": False,
            "created_at": now(),
        }).inserted_id

    spicy = {
        "_id": ObjectId(), "name": "Nivel de picante", "description": "Elige uno",
        "required": True, "limit": 1,
        "options": [option("Sin picante", 0), option("Medio", 0), option("Picante", 0)],
    }
    extras = {
        "_id": ObjectId(), "name": "Extras", "description": "Agrega lo que quieras",
        "required": False, "limit": 3,
        "options": [option("Huevo frito", 1.5), option("Queso", 1.0), option("Kimchi extra", 1.25)],
    }
    products = {
        "bibimbap": product("Bibimbap", "Arroz con vegetales, carne y huevo", 9.5, [spicy, extras]),
        "ramen": product("Ramen coreano", "Fideos en caldo picante", 8.0, [spicy], offer_price=6.5),
        "kimbap": product("Kimbap", "Rollo de arroz con vegetales", 6.0, [extras]),
        "pollo": product("Pollo frito coreano", "Pollo crujiente con salsa dulce", 10.0, [spicy]),
        "te": product("Té de cebada", "Bebida fría", 2.5),
        "soda": product("Soda de melón", "Bebida coreana", 3.0),
    }

    all_day = [{"day": day, "start": 0, "end": 24 * 60 - 1} for day in DAYS]

    def store(name, address, lat, lng, product_keys):
        return db.stores.insert_one({
            "name": name,
            "description": "Comida coreana (tienda de demostración)",
            "address": address,
            "image_url": image_url,
            "location": {"type": "Point", "coordinates": [lng, lat]},  # GeoJSON: [lng, lat]
            "rating": 4.5,
            "average_price_per_person": 12,
            "delivery_time_minutes": 35,
            "categories": [],
            "catalogs": [{
                "_id": ObjectId(), "name": "Menú", "availability": all_day,
                "products": [products[k] for k in product_keys],
            }],
            "enabled": True,
            "_deleted": False,
            "created_at": now(),
        }).inserted_id

    stores = {
        "zona10": store("SIT Demo Zona 10", "Zona 10, Ciudad de Guatemala", 14.5995, -90.5074,
                        ["bibimbap", "ramen", "kimbap", "te", "soda"]),
        "zona4": store("SIT Demo Zona 4", "Zona 4, Ciudad de Guatemala", 14.6180, -90.5155,
                       ["pollo", "ramen", "soda"]),
    }

    for order, (name, keys) in enumerate([
        ("Platos fuertes", ["bibimbap", "ramen", "pollo"]),
        ("Entradas", ["kimbap"]),
        ("Bebidas", ["te", "soda"]),
    ], start=1):
        db.categories.insert_one({
            "name": name, "order": order, "products": [products[k] for k in keys],
            "enabled": True, "_deleted": False, "created_at": now(),
        })
    return stores, products


def seed_users(db, role_ids: dict, stores: dict) -> None:
    """Crea un usuario demo por rol (y un segundo cliente para probar permisos)."""
    address = {
        "_id": ObjectId(), "latitud": 14.6000, "longitud": -90.5080,
        "exactAddress": "Av. La Reforma 10-00, Zona 10", "references": "Edificio demo",
        "city": "Ciudad de Guatemala", "description": "Casa",
    }

    def user(email, first_name, role, apps, stores_=(), customer=False):
        doc = {
            "email": email,
            "password": generate_password_hash(DEMO_PASSWORD),
            "first_name": first_name,
            "last_name": "Demo",
            "phone": "+50200000000",
            "role": role_ids[role],
            "apps": apps,
            "stores": list(stores_),
            "enabled": True,
            "email_verified": True,
            "created_at": now(),
            "created_by": "seed",
        }
        if customer:
            doc["onboarding"] = {"step": OnboardingStep.CONFIRM_AND_FINALIZE.value}
            doc["birthdate"] = datetime(1995, 5, 20)
            doc["addresses"] = [{**address, "_id": ObjectId()}]
        db.users.insert_one(doc)

    user("demo.dev-admin@example.com", "Dev", "dev-admin", ["web"])
    user("demo.stores-admin@example.com", "Supervisor", "stores-admin", ["web"])
    user("demo.store-admin@example.com", "Encargado", "store-admin", ["web"], [stores["zona10"]])
    user("demo.customer@example.com", "Cliente", "customer", ["mobile"], customer=True)
    user("demo.customer2@example.com", "Cliente2", "customer", ["mobile"], customer=True)


def seed_orders(db, stores: dict) -> None:
    """Pedidos y reseñas de ejemplo para que el panel de inicio del admin tenga datos."""
    customer = db.users.find_one({"email": "demo.customer@example.com"})
    store_names = {s["_id"]: s["name"] for s in db.stores.find({}, {"name": 1})}
    # (tienda, estado, total, hace cuántas horas)
    demo_orders = [
        ("zona10", "pending", 12.50, 0.2),
        ("zona10", "pending", 8.75, 0.6),
        ("zona10", "accepted", 15.00, 1),
        ("zona10", "ready_to_pick_up", 9.25, 2),
        ("zona10", "completed", 22.40, 3),
        ("zona10", "completed", 18.10, 30),
        ("zona10", "rejected", 6.00, 50),
        ("zona10", "completed", 31.90, 100),
        ("zona4", "pending", 11.00, 0.4),
        ("zona4", "completed", 14.60, 5),
        ("zona4", "cancelled", 7.30, 75),
    ]
    for number, (store_key, status, total, hours_ago) in enumerate(demo_orders, start=1):
        result = db.orders.insert_one({
            "order_number": number,
            "user_id": customer["_id"],
            "cart": [],
            "subtotal": total, "discount": 0, "tax": 0, "shipping_cost": 0, "total": total,
            "status": status,
            "created_at": now() - timedelta(hours=hours_ago),
            "customer": {
                "_id": customer["_id"], "name": f"{customer['first_name']} {customer['last_name']}",
                "email": customer["email"], "phone": customer["phone"],
            },
            "order_type": "pickup",
            "address": {},
            "store": stores[store_key],
        })
        if status == "completed":
            db.ratings.insert_one({
                "comment": "¡Muy rico, volveré!" if number % 2 else "Tardó un poco, pero bien.",
                "rating": 5 if number % 2 else 4,
                "customer": {
                    "_id": customer["_id"], "first_name": customer["first_name"], "last_name": customer["last_name"],
                    "phone": customer["phone"], "email": customer["email"],
                },
                "store": {"_id": stores[store_key], "name": store_names[stores[store_key]]},
                "order_id": result.inserted_id,
                "created_at": now() - timedelta(hours=hours_ago - 0.5),
                "date": now() - timedelta(hours=hours_ago - 0.5),
                "_deleted": False,
                "enabled": False,
            })


def main() -> None:
    config = get_config()
    ensure_local_database(config.MONGO_URI)

    client = MongoClient(config.MONGO_URI)
    db = client.get_default_database(default=config.MONGO_DB or "marketplace")
    print(f"📌 Cargando datos demo en '{db.name}' (se borran los datos anteriores)...")
    for name in db.list_collection_names():
        db.drop_collection(name)

    app_ids = {a["type"]: db.apps.insert_one(dict(a)).inserted_id for a in APPS_DATA}
    db.config.insert_many([dict(c) for c in CONFIG_DATA])
    role_ids = seed_roles(db, app_ids)

    image_url = f"{config.API_URL}/static/assets/logo.png"
    stores, _ = seed_catalog(db, image_url)
    db.stores.create_index([("location", GEOSPHERE)])
    seed_users(db, role_ids, stores)
    seed_orders(db, stores)

    db.banners.insert_one({
        "name": "Bienvenida", "description": "Prueba el bibimbap", "store_id": stores["zona10"],
        "thumbnail_url": image_url, "enabled": True, "_deleted": False, "created_at": now(),
    })
    db.coupons.insert_one({
        "code": "BIENVENIDA10", "scope": "code", "type": "percentage", "value": 10, "max_discount": 5,
        "min_order_value": 0, "max_uses": 100, "multiple_uses_per_user": True,
        "start_date": now() - timedelta(days=1), "end_date": now() + timedelta(days=365),
        "enabled": True, "_deleted": False, "created_at": now(),
    })

    print("✅ Listo. Usuarios (contraseña: %s):" % DEMO_PASSWORD)
    for role in ROLE_DESCRIPTIONS:
        print(f"   - demo.{role}@example.com")
    print("   - demo.customer2@example.com (segundo cliente, para probar permisos)")
    print("   Cupón: BIENVENIDA10")


if __name__ == "__main__":
    main()
