"""
Módulo que contiene las colecciones y los datos iniciales (seeds) para la base de datos.

Este módulo define:
- Las colecciones que deben existir en la base de datos.
- Los datos iniciales para algunas colecciones como `apps` y `roles`.

Se utiliza en la configuración de la base de datos para garantizar que todas las colecciones
estén presentes y que las colecciones críticas tengan datos por defecto.
"""

from typing import List, Dict, Any

# Lista de colecciones que deben existir en la base de datos.
COLLECTIONS: List[str] = ["apps", "banners", "config", "coupons", "orders", "pages", "products", "resources", "roles", "stores", "users", "ratings", "categories"]

# Datos iniciales para la colección "apps"
APPS_DATA: List[Dict[str, Any]] = [
    {
        "name": "Web App",
        "type": "web",
        "created_at": "2024-12-26T00:00:00Z"
    },
    {
        "name": "Mobile App",
        "type": "mobile",
        "created_at": "2024-12-26T00:00:00Z"
    },
]

# Datos iniciales para la colección "roles"
ROLES_DATA: List[Dict[str, Any]] = [
    {
        "name": "customer",
        "description": "Acceso a la aplicación móvil como cliente",
        "pages": [],
        "updated_at": "2025-01-22T02:25:13.172794+00:00",
        "updated_by": "axell.dev@thinkotb.io"
    },
    {
        "name": "dev-admin",
        "description": "Administra configuraciones del sistema",
        "pages": [],
        "updated_at": "2025-01-22T02:25:13.172794+00:00",
        "updated_by": "axell.dev@thinkotb.io"
    },
    {
        "name": "stores-admin",
        "description": "Acceso a administrar todas las tiendas",
        "pages": [],
        "updated_at": "2024-12-26T00:00:00Z"
    },
    {
        "name": "Admin de Tienda",
        "description": "Acceso a administrar una tienda específica",
        "pages": [],
        "updated_at": "2024-12-26T00:00:00Z"
    },
]

CONFIG_DATA: List[Dict[str, Any]] = [
    {
        "key": "shipping_cost",
        "value": 5.99,
        "currency": "USD",
        "created_at": "2025-03-10T10:00:00Z"
    },
    {
        "key": "contact_phone",
        "value": "+5023490993",
        "created_at": "2025-03-10T10:00:00Z"
    },
    {
        "key": "order_states",
        # Transiciones permitidas: estado actual -> estados siguientes.
        # Deben coincidir con los estados que usan el código y los frontends.
        "states": {
            "pending": ["accepted", "rejected", "canceled"],
            "accepted": ["ready_to_pick_up", "canceled"],
            "ready_to_pick_up": ["completed"]
        },
        "created_at": "2025-03-10T10:00:00Z"
    }
]