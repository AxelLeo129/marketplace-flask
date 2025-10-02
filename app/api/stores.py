import re
from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.schemas.stores import EditStoreSchema, ListStoreRequestSchema, MerchantByProductSchema, NearbyStoresRequestSchema, StoreSchema
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app import mongo
from . import api_bp
from app.utils.response import format_response 

@api_bp.route("/stores/nearby")
class NearbyStores(MethodView):
    """
    Recupera las tiendas geográficamente más cercanas al punto proporcionado,
    con paginación y ordenamiento opcional.
    """
    decorators = [jwt_required()]

    @validate_access("/stores", "read")
    @api_bp.arguments(NearbyStoresRequestSchema, location="query", as_kwargs=True)
    def get(self, lat, lng, radius, page, per_page, sort_by, sort_order):
        # 1) Cálculo de skip/limit
        skip = (page - 1) * per_page

        # 2) Valor numérico para $sort
        sort_val = sort_order.value if hasattr(sort_order, 'value') else sort_order
        sort_dir = -1 if str(sort_val).upper() == "DESC" else 1

        # 3) Pipeline de geo-búsqueda
        pipeline = [
            {
                "$geoNear": {
                    "near": {
                        "type": "Point",
                        "coordinates": [lng, lat]
                    },
                    "distanceField": "distance",
                    "maxDistance": radius,
                    "spherical": True,
                    "query": {
                        "_deleted": {"$ne": True}
                    }
                }
            }
        ]

        # 4) Ordenamiento opcional
        if sort_by:
            pipeline.append({ "$sort": { sort_by: sort_dir } })

        # 5) Facet para paginar y contar
        pipeline.append({
            "$facet": {
                "totalData": [
                    { "$skip": skip },
                    { "$limit": per_page },
                    { "$project": { "password": 0 } }
                ],
                "totalCount": [
                    { "$count": "count" }
                ]
            }
        })

        # 6) Ejecución de la agregación
        results = list(mongo.db.stores.aggregate(pipeline))

        # 7) Extracción de datos y metadatos
        facet       = results[0] if results else {"totalData": [], "totalCount": []}
        items       = oid_to_string(facet["totalData"])
        total_count = facet["totalCount"][0]["count"] if facet["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        # 8) Respuesta
        return format_response(200, {
            "items":        items,
            "total_items":  total_count,
            "total_pages":  total_pages,
            "current_page": page,
            "per_page":     per_page
        }, "Nearby stores retrieved successfully")

@api_bp.route("/stores/by-product-nearby")
class StoresByProductNearby(MethodView):
    """
    Busca tiendas que vendan productos cuyo nombre coincida con `product_name`,
    ordenadas por cercanía a unas coordenadas dadas.
    """
    decorators = [jwt_required()]

    @validate_access("/stores", "read")
    @api_bp.arguments(MerchantByProductSchema, location="query", as_kwargs=True)
    def get(self, product_name, lat, lng, radius, page, per_page, sort_by=None, sort_order="ASC"):
        # 1) Encontrar los IDs de todos los productos cuyo name coincida con product_name
        prod_cursor = mongo.db.products.find(
            {
                "name": {"$regex": product_name, "$options": "i"},
                "enabled": True,
                "_deleted": False
            },
            {"_id": 1}
        )
        prod_ids = [doc["_id"] for doc in prod_cursor]

        # Si no hay coincidencias, devolvemos respuesta vacía
        if not prod_ids:
            return format_response(200, {
                "items": [],
                "total_items": 0,
                "total_pages": 0,
                "current_page": page,
                "per_page": per_page
            }, "Nearby merchants retrieved successfully")

        # 2) Calcular skip/limit para paginación
        skip = (page - 1) * per_page
        sort_order_value = SortOrder.ASC.value if sort_order.upper() == "ASC" else SortOrder.DESC.value

        # 3) Pipeline de geo-búsqueda + filtro por catálogo (usamos query dentro de $geoNear)
        pipeline = [
            {
                "$geoNear": {
                    "near": {
                        "type": "Point",
                        "coordinates": [lng, lat]
                    },
                    "distanceField": "distance",
                    "maxDistance": radius,
                    "spherical": True,
                    "query": {
                        "categories.products": {"$in": prod_ids},
                        "_deleted": {"$ne": True}
                    }
                }
            }
        ]

        # 4) Si se pide ordenar por otro campo además de distancia
        if sort_by:
            pipeline.append({"$sort": {sort_by: sort_order_value}})

        # 5) Facet para paginar y contar
        pipeline.append({
            "$facet": {
                "totalData": [
                    {"$skip": skip},
                    {"$limit": per_page},
                    {"$project": {"password": 0, "pipeline_data": 0}}
                ],
                "totalCount": [
                    {"$count": "count"}
                ]
            }
        })

        # 6) Ejecutar agregación
        results = list(mongo.db.stores.aggregate(pipeline))

        # 7) Empaquetar respuesta
        items = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        return format_response(200, {
            "items":        items,
            "total_items":  total_count,
            "total_pages":  total_pages,
            "current_page": page,
            "per_page":     per_page
        }, "Nearby merchants retrieved successfully")

@api_bp.route("/stores")
class Stores(MethodView):
    """
    Clase que gestiona las operaciones a nivel de colección para tiendas.

    Métodos:
        - get: Retorna una lista paginada de tiendas según los filtros especificados.
        - post: Crea una nueva tienda en la colección.
    """
    decorators = [jwt_required()]

    @validate_access("/stores", "read")
    @api_bp.arguments(ListStoreRequestSchema, location="query", as_kwargs=True)
    def get(self, **pagination_options):
        """
        Recupera una lista paginada de tiendas con filtros opcionales.

        Args:
            pagination_options (dict): Puede incluir:
                - page (int): Página actual.
                - per_page (int): Cantidad de elementos por página.
                - sort_by (str): Campo por el que se ordenarán los resultados.
                - sort_order (str): 'asc' o 'desc'.
                - search (str): Término de búsqueda por nombre.

        Returns:
            JSON: Resultado paginado con lista de tiendas.
        """
        try:
            # Valores predeterminados para paginación
            page = int(pagination_options.get("page", 1))
            per_page = int(pagination_options.get("per_page", 10))
            sort_by = pagination_options.get("sort_by")
            sort_order: SortOrder = pagination_options.get("sort_order", SortOrder.ASC)
            search: str = pagination_options.get("search")
            favorites  = pagination_options.get("favorites", False)
            lng = pagination_options.get("lng")
            lat = pagination_options.get("lat")
            radius = pagination_options.get("radius")

            # Paginación y ordenamiento
            skip = (page - 1) * per_page
            data_step = []
            if sort_by:
                data_step.append({"$sort": {sort_by: sort_order.value}})
            data_step.append({"$skip": skip})
            data_step.append({"$limit": per_page})

            # Obtener usuario y rol
            user_email = get_jwt_identity()
            user = mongo.db.users.find_one({"email": user_email, "_deleted": {"$ne": True}})
            if not user:
                return format_response(404, {"error": "User not found"}, "Not Found")

            role = mongo.db.roles.find_one({"_id": ObjectId(user["role"])})
            if not role:
                return format_response(404, {"not-found": "Role not found"}, "Not Found")

            # Filtro base
            filter_criteria = {"_deleted": {"$ne": True}}

            # — Si piden sólo favoritos, obtenemos primero los IDs de orders —
            if favorites:
                # Extraemos los store IDs donde el usuario ya hizo al menos un pedido
                fav_ids = mongo.db.orders.distinct("store", {"user_id": user["_id"]})
                if not fav_ids:
                    return format_response(200, {
                        "items": [], "total_items": 0,
                        "total_pages": 0,
                        "current_page": page,
                        "per_page": per_page
                    }, "No favorite stores found")
                filter_criteria["_id"] = {"$in": fav_ids}

            else:
                # Si no tiene acceso a todas las tiendas, filtrar por las que tenga acceso
                if not role.get("all_stores", False):
                    user_stores = user.get("stores", [])
                    if not user_stores:
                        return format_response(200, {
                            "items": [],
                            "total_items": 0,
                            "total_pages": 0,
                            "current_page": page,
                            "per_page": per_page
                        }, "No stores found for this user")

                    filter_criteria["_id"] = {"$in": [ObjectId(store_id) for store_id in user_stores]}

                # Filtro por búsqueda (si se envía)
                if search:
                    filter_criteria["name"] = {"$regex": re.escape(search), "$options": "i"}

            # Pipeline de agregación
            pipeline = [
                *([{
                  "$geoNear": {
                    "near": {
                      "type": "Point",
                      "coordinates": [lng, lat]
                    },
                    "distanceField": "distance",
                    "maxDistance": radius,
                    "spherical": True,
                    "query": {
                      "_deleted": {"$ne": True}
                    }
                  }
                }] if radius else []),
                {"$match": filter_criteria},
                {"$facet": {
                    "totalData": data_step,
                    "totalCount": [{"$count": "count"}]
                }},
                {"$project": {"totalData.password": 0, "totalData.pipeline_data": 0}},
            ]

            results = list(mongo.db.stores.aggregate(pipeline))

            # Extraer resultados
            stores = oid_to_string(results[0]["totalData"]) if results else []
            total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
            total_pages = (total_count + per_page - 1) // per_page

            return format_response(200, {
                "items": stores,
                "total_items": total_count,
                "total_pages": total_pages,
                "current_page": page,
                "per_page": per_page,
            }, "Stores retrieved successfully")

        except Exception as e:
            return format_response(500, {"error": f"Error retrieving stores: {str(e)}"}, "Internal Server Error")


    @validate_access("/stores", "create")
    @api_bp.arguments(StoreSchema)
    def post(self, store_data: StoreSchema):
        """
        Crea una nueva tienda con solo nombre e imagen.

        Args:
            store_data (StoreSchema): Datos de la tienda a registrar.

        Returns:
            JSON: Mensaje de éxito con el ID de la tienda creada.
        """
        try:
            new_store = {
                "name": store_data["name"],
                "image_url": store_data["image_url"],
                "categories": [],
                "catalogs": [],
                "enabled": False,
                "created_at": now(),
                "created_by": get_jwt_identity(),
                "_deleted": False
            }
            result = mongo.db.stores.insert_one(new_store)

            return format_response(201, {"entity_id": str(result.inserted_id)}, "Store created successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error creating store: {str(e)}"]}, "Internal Server Error")


@api_bp.route("/stores/<string:store_id>")
class Store(MethodView):
    """
    Clase que gestiona las operaciones a nivel de documento para tiendas.

    Métodos:
        - get: Recupera una tienda específica por su ID.
        - patch: Actualiza una tienda existente.
        - delete: Elimina una tienda (eliminado lógico).
    """
    decorators = [jwt_required()]

    @validate_access("/stores", "read")
    def get(self, store_id: str):
        """
        Obtiene la información de una tienda excluyendo categorías, catálogos y sus productos relacionados.

        Validaciones:
            - Si el usuario tiene acceso a todas las tiendas (`role["all_stores"]` es `True`), devuelve la tienda.
            - Si `role["all_stores"]` es `False`, verifica que la tienda esté en `user["stores"]`.

        Args:
            store_id (str): ID de la tienda.

        Returns:
            JSON: Datos de la tienda excluyendo categorías, catálogos y sus productos relacionados.
        """
        try:
            # Obtener usuario autenticado
            user_email = get_jwt_identity()
            user = mongo.db.users.find_one({"email": user_email, "_deleted": {"$ne": True}})
            if not user:
                return format_response(404, {"error": "User not found"}, "Not Found")

            # Obtener el rol del usuario
            role = mongo.db.roles.find_one({"_id": ObjectId(user["role"])})
            if not role:
                return format_response(404, {"not-found": "Role not found"}, "Not Found")

            # Validar si el usuario tiene acceso a esta tienda
            if not role.get("all_stores", False):
                user_stores = user.get("stores", [])
                if store_id not in user_stores:
                    return format_response(403, {"error": "Forbidden: No access to this store"}, "Forbidden")

            # Construcción del pipeline de agregación (sin categorías, catálogos ni productos relacionados)
            pipeline = [
                {"$match": {"_id": ObjectId(store_id), "_deleted": {"$ne": True}}},
                {"$project": {
                    "_id": 1,
                    "name": 1,
                    "image_url": 1,
                    "enabled": 1,
                    "average_price_per_person": 1,
                    "delivery_time_minutes": 1,
                    "rating": 1,
                    "description": 1,
                    "address": 1,
                    "location": 1,
                }}
            ]

            # Ejecutar la consulta a la base de datos
            store = list(mongo.db.stores.aggregate(pipeline))

            if not store:
                return format_response(404, {"not-found": ["Store not found"]}, "Entity not found")

            return format_response(200, oid_to_string(store[0]), "Success")

        except Exception as e:
            return format_response(500, {"general": [f"Error fetching store: {str(e)}"]}, "Internal Server Error")

    @validate_access("/stores", "update")
    @api_bp.arguments(EditStoreSchema)
    def patch(self, store_data: EditStoreSchema, store_id: str):
        """
        Actualiza la información de una tienda sin modificar categorías ni catálogos.

        Args:
            store_data (EditStoreSchema): Datos de la tienda a actualizar.
            store_id (str): ID de la tienda.

        Returns:
            JSON: Mensaje de éxito con el ID de la tienda actualizada.
        """
        try:
            existing_store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not existing_store:
                return format_response(404, {"not-found": "Store not found"}, "Entity not found")

            data = store_data

            # 2) Campos estáticos (sin lat/lng)
            static_keys = [
                "name", "image_url", "enabled", "rating",
                "average_price_per_person", "delivery_time_minutes", "address", "description"
            ]
            update_fields = {
                key: data[key]
                for key in static_keys
                if key in data
            }

            # 3) Reconstruyo location GeoJSON si cambian lat o lng
            #    Tomo de data si viene; si no, de existing["location"]["coordinates"]
            if "latitude" in data or "longitude" in data:
                # Extraigo coords viejas (o [lng,lat] por defecto)
                old_coords = existing_store.get("location", {}).get("coordinates", [None, None])
                lng_old, lat_old = old_coords if len(old_coords) == 2 else (None, None)

                # Sustituyo solo lo que venga
                lat = data.get("latitude", lat_old)
                lng = data.get("longitude", lng_old)

                # Asegúrate de que ambos existen ahora
                if lat is None or lng is None:
                    return format_response(400, {"location": ["Both latitude and longitude are required"]},
                                        "Bad Request")

                update_fields["location"] = {
                    "type": "Point",
                    "coordinates": [lng, lat]
                }

            update_fields.update({"updated_at": now(), "updated_by": get_jwt_identity()})

            # Actualizar solo si hay cambios
            result = mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": update_fields})

            if result.modified_count > 0:
                return format_response(200, {"entity_id": store_id}, "Store updated successfully")
            else:
                return format_response(200, {"entity_id": store_id}, "No changes made to the store")

        except Exception as e:
            return format_response(500, {"general": [f"Error updating product: {str(e)}"]}, "Internal Server Error")

    @validate_access("/stores", "delete")
    def delete(self, store_id: str):
        """
        Realiza un eliminado lógico de una tienda.

        Args:
            store_id (str): ID de la tienda a eliminar.

        Returns:
            JSON: Mensaje de éxito o error si la tienda no existe.
        """
        if not mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}}):
            return format_response(404, {"not-found": "Store not found"}, "Entity not found")
        
        result = mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": {"_deleted": True}})

        if result.modified_count > 0:
            return format_response(200, {"entity_id": store_id}, "Store deleted successfully")
        else:
            return format_response(404, {"not-found": "Store not found"}, "Entity not found")
