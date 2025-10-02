from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import jwt_required
from app.schemas.stores_catalogs import GetCatalogRequestSchema, StoreCatalogSchema, ListCatalogRequestSchema, BaseStoreCatalogSchema, AdminListCatalogRequestSchema
from app import mongo
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app.utils.response import format_response
from . import api_bp
import traceback

@api_bp.route("/store-catalogs/admin/<string:store_id>")
class StoreCatalogAdmin(MethodView):
    """
    Clase para manejar los catálogos de una tienda desde el panel de administración.
    """

    decorators = [jwt_required()]

    @validate_access("/store-catalogs", "read")
    @api_bp.arguments(AdminListCatalogRequestSchema, location="query")
    def get(self, pagination_options: AdminListCatalogRequestSchema, store_id: str):
        """
        Obtiene los catálogos de una tienda.

        Args:
            pagination_options (ListCatalogRequestSchema): Opciones de paginación.
            - 'page' (int): Página actual.
            - 'per_page' (int): Cantidad de elementos por página.
            - 'search' (str): Búsqueda por nombre de categoría.

        Returns:
            JSON: Lista de catálogos de la tienda.
        """
        try:
            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"error": ["Store not found"]}, "Not Found")

            # Configurar paginación
            page = int(pagination_options.get("page", 1))
            per_page = int(pagination_options.get("per_page", 10))
            search: str = pagination_options.get("search")
            skip = (page - 1) * per_page

            catalogs = store.get("catalogs", [])
            
            # Aplicar filtro por búsqueda de nombre de categoría
            if search:
                catalogs = [c for c in catalogs if search.lower() in c["name"].lower()]

            total_items = len(catalogs)
            total_pages = (total_items + per_page - 1) // per_page
            paginated_catalogs = catalogs[skip:skip + per_page]

            return format_response(200, {
                "items": paginated_catalogs,
                "total_items": total_items,
                "total_pages": total_pages,
                "current_page": page,
                "per_page": per_page,
            }, "Store catalogs retrieved successfully")

        except Exception as e:
            return format_response(500, {"error": f"Error retrieving catalogs: {str(e)}"}, "Internal Server Error") 

@api_bp.route("/store-catalogs/<string:store_id>")
class StoreCatalog(MethodView):
    """
    Clase para manejar los catálogos de una tienda.

    Métodos:
        - get: Obtiene la lista paginada de catálogos de una tienda.
        - post: Crea un nuevo catálogo en la tienda.
    """

    decorators = [jwt_required()]

    @validate_access("/store-catalogs", "read")
    @api_bp.arguments(ListCatalogRequestSchema, location="query")
    def get(self, pagination_options: ListCatalogRequestSchema, store_id: str):
        """
        Obtiene los catálogos de una tienda.

        Args:
            pagination_options (ListCatalogRequestSchema): Opciones de paginación.
                - 'page' (int): Página actual.
                - 'per_page' (int): Cantidad de elementos por página.
                - 'category_search' (str): Búsqueda por nombre de categoría.
                - 'product_search' (str): Búsqueda por nombre de producto.
                - 'has_offer' (bool): Filtro para productos con oferta.
                - 'is_new' (bool): Filtro para productos nuevos.

        Returns:
            JSON: Lista de catálogos de la tienda.
        """
        try:
            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"error": ["Store not found"]}, "Not Found")

            # Configurar paginación
            page = int(pagination_options.get("page", 1))
            per_page = int(pagination_options.get("per_page", 10))
            search: str = pagination_options.get("category_search")
            product_search: str = pagination_options.get("product_search")  # Nuevo parámetro
            has_offer = pagination_options.get("has_offer")
            is_new = pagination_options.get("is_new")
            skip = (page - 1) * per_page

            catalogs = store.get("catalogs", [])

            # Filtrar por nombre de categoría
            if search:
                catalogs = [c for c in catalogs if search.lower() in c["name"].lower()]

            total_items = len(catalogs)
            total_pages = (total_items + per_page - 1) // per_page
            paginated_catalogs = catalogs[skip:skip + per_page]

            # Obtener productos filtrados por nombre para cada catálogo
            for catalog in paginated_catalogs:
                product_ids = catalog.get("products", [])
                product_filter = {"_id": {"$in": product_ids}, "_deleted": {"$ne": True}}
                
                if product_search:
                    product_filter["name"] = {"$regex": product_search, "$options": "i"}

                if has_offer is not None:
                    product_filter["has_offer"] = has_offer

                if is_new is not None:
                    product_filter["is_new"] = is_new

                catalog["products"] = list(mongo.db.products.find(
                    product_filter,
                    {"_id": 1, "name": 1, "price": 1, "thumbnail": 1, "sale_price": 1, "is_new": 1, "has_offer": 1}
                ))

            return format_response(200, {
                "items": paginated_catalogs,
                "total_items": total_items,
                "total_pages": total_pages,
                "current_page": page,
                "per_page": per_page,
            }, "Store catalogs retrieved successfully")

        except Exception as e:
            return format_response(500, {"error": f"Error retrieving catalogs: {str(e)}"}, "Internal Server Error")

    @validate_access("/store-catalogs", "create")
    @api_bp.arguments(BaseStoreCatalogSchema)
    def post(self, data: BaseStoreCatalogSchema, store_id: str):
        """
        Crea un nuevo catálogo dentro de una tienda.

        Args:
            store_id (str): ID de la tienda.

        Request Body:
            - name (str): Nombre del catálogo a crear.

        Returns:
            JSON: Respuesta con el ID del catálogo creado.
        """
        try:
            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"not-found": ["Store not found"]}, "Not Found")
            catalogs = store.get("catalogs", [])
            catalog_name = data.get("name")
            catalog_found = next((c for c in catalogs if c["name"] == catalog_name), None)

            if catalog_found:
                return format_response(400, {"conflict": ["Catalog already exists"]}, "Bad Request")
            
            new_catalog_id = ObjectId()
            catalog = { "name": catalog_name, "_id": new_catalog_id, "products": [], "availability": [] }
            catalogs.append(catalog)

            mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": {"catalogs": catalogs}})

            return format_response(201, {"entity_id": str(new_catalog_id)}, "Store catalog created successfully")

        except Exception as e:
            return format_response(500, {"error": [f"Error creating catalog: {str(e)}"]}, "Internal Server Error")

@api_bp.route("/store-catalogs/<string:store_id>/<string:catalog_id>")
class StoreCatalogDetails(MethodView):
    """
    Clase para manejar las operaciones sobre un catálogo específico de una tienda.

    Métodos:
        - delete: Elimina un catálogo de una tienda.
        - patch: Actualiza un catálogo de una tienda.
    """

    decorators = [jwt_required()]

    @validate_access("/store-catalogs", "delete")
    def delete(self, store_id: str, catalog_id: str):
        """
        Elimina todas las catálogos de una tienda.

        Args:
            store_id (str): ID de la tienda.

        Returns:
            JSON: Mensaje de éxito si se eliminaron correctamente.
        """
        try:
            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"not-found": ["Store not found"]}, "Not Found")
            
            catalogs = store.get("catalogs", [])
            catalog_found = next((c for c in catalogs if c["_id"] == ObjectId(catalog_id)), None)
            if not catalog_found:
                return format_response(404, {"not-found": ["Catalog not found"]}, "Not Found")
            
            catalogs.remove(catalog_found)

            mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": {"catalogs": catalogs}})

            return format_response(201, { "entity_id": catalog_id }, "Store catalog deleted successfully")
        except Exception as e:
            return format_response(500, {"general": [f"Error deleting store catalog: {str(e)}"]}, "Internal Server Error")
    
    @validate_access("/store-catalogs", "read")
    @api_bp.arguments(GetCatalogRequestSchema, location="query")
    def get(self, arguments: GetCatalogRequestSchema, store_id: str, catalog_id: str):
        """
        Obtiene un catálogo de tienda por su ID, con opción de filtrar sus productos por nombre, si es nuevo o si tiene oferta.

        Query Params (opcionales):
            - name (str): Buscar por nombre de producto.
            - is_new (bool): Filtrar productos nuevos.
            - has_offer (bool): Filtrar productos con oferta.
            - sort_by (str): Campo por el cual ordenar (por defecto: created_at).
            - sort_order (str): asc o desc (por defecto: desc)

        Args:
            store_id (str): ID de la tienda.
            catalog_id (str): ID del catálogo.

        Returns:
            JSON: Datos del catálogo con los productos filtrados si se especifican filtros.
        """
        try:
            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"not-found": ["Store not found"]}, "Not Found")

            catalogs = store.get("catalogs", [])
            catalog_found = next((c for c in catalogs if c["_id"] == ObjectId(catalog_id)), None)

            if not catalog_found:
                return format_response(404, {"not-found": ["Catalog not found"]}, "Not Found")

            product_ids = catalog_found.get("products", [])
            if not product_ids:
                catalog_found["products"] = []
                return format_response(200, catalog_found, "Store catalog retrieved successfully")

            # Filtros desde query params
            name = arguments.get("name")
            is_new = arguments.get("is_new")
            has_offer = arguments.get("has_offer")

            # Ordenamiento dinámico
            sort_by = arguments.get("sort_by") or "created_at"
            sort_order = arguments.get("sort_order") or SortOrder.DESC
            if isinstance(sort_order, str):
                try:
                    sort_order = SortOrder[sort_order.upper()]
                except KeyError:
                    sort_order = SortOrder.DESC
            sort_direction = sort_order.value

            # Construir filtro de productos
            product_filter = {"_id": {"$in": product_ids}, "_deleted": {"$ne": True}}

            if name:
                product_filter["name"] = {"$regex": name, "$options": "i"}

            if is_new is not None:
                product_filter["is_new"] = is_new

            if has_offer is not None:
                product_filter["has_offer"] = has_offer

            catalog_found["products"] = list(
                mongo.db.products.find(
                    product_filter,
                    {
                        "_id": 1,
                        "name": 1,
                        "price": 1,
                        "thumbnail": 1,
                        "sale_price": 1,
                        "is_new": 1,
                        "has_offer": 1,
                        "created_at": 1
                    }
                ).sort(sort_by, sort_direction)
            )

            return format_response(200, catalog_found, "Store catalog retrieved successfully")
        except Exception as e:
            return format_response(500, {"general": [f"Error retrieving store catalog: {str(e)}"]}, "Internal Server Error")
        
    @validate_access("/store-catalogs", "update")
    @api_bp.arguments(BaseStoreCatalogSchema)
    def patch(self, data: BaseStoreCatalogSchema, store_id: str, catalog_id: str):
        """
        Actualiza una catálogo de tienda.

        Args:
            store_id (str): ID de la tienda.
            catalog_id (str): ID de la catálogo.

        Request Body:
            - name (str): Nombre de la catálogo.
            - availability (list): Disponibilidad del catálogo (horarios).

        Returns:
            JSON: Mensaje de éxito si se actualizó correctamente.
        """
        try:
            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"not-found": ["Store not found"]}, "Not Found")
            
            catalogs = store.get("catalogs", [])
            name = data.get("name")
            availability = data.get("availability", [])

            catalog_found = next((c for c in catalogs if c["_id"] == ObjectId(catalog_id)), None)
            if not catalog_found:
                return format_response(404, {"not-found": ["Catalog not found"]}, "Not Found")

            if any(c["name"] == name and c["_id"] != ObjectId(catalog_id) for c in catalogs):
                return format_response(400, {"conflict": ["Catalog name already exists"]}, "Bad Request")

            if name:
                catalog_found["name"] = name
            if len(availability) > 0:
                catalog_found["availability"] = availability

            mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": {"catalogs": catalogs}})

            return format_response(201, { "entity_id": catalog_id }, "Store catalog updated successfully")

        except Exception as e:
            return format_response(500, {"general": str(e)}, "Internal Server Error")        

@api_bp.route("/store-catalogs/<string:store_id>/<string:catalog_id>/assign")
class StoreCatalogAssign(MethodView):
    """
    Clase para asignar productos y disponibilidad a un catálogo en una tienda.

    Métodos:
        - patch: Asigna productos y horarios de disponibilidad a un catálogo específico en una tienda.
    """

    decorators = [jwt_required()]

    @validate_access("/store-catalogs", "update")
    @api_bp.arguments(StoreCatalogSchema)
    def patch(self, data: StoreCatalogSchema, store_id: str, catalog_id: str):
        """
        Asigna productos a un catálogo en una tienda.

        Args:
            store_id (str): ID de la tienda.
            catalog_id (str): ID del catálogo.

        Request Body:
            - products (list): Lista de ObjectId de productos a agregar. 

        Returns:
            JSON: Mensaje de éxito si se actualizó correctamente.
        """
        try:
            
            product_ids = [ObjectId(pid) for pid in data.get("products", [])]

            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"error": ["Store not found"]}, "Not Found")

            catalogs = store.get("catalogs", [])
            catalog_found = next((c for c in catalogs if c["_id"] == ObjectId(catalog_id)), None)

            if not catalog_found:
                return format_response(404, {"not-found": "Catalog not found"}, "Not Found")    

            # Agregar nuevos productos sin duplicados
            catalog_found["products"] = list(set(catalog_found["products"]) | set(product_ids))

            # Guardar los cambios en la DB
            mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": {"catalogs": catalogs}})

            return format_response(200, {"message": "Products assigned to catalog successfully"}, "Success")

        except Exception as e:
            print(traceback.format_exc())
            return format_response(500, {"error": [f"Error assigning product to catalog: {str(e)}"]}, "Internal Server Error")

@api_bp.route("/store-catalogs/<string:store_id>/<string:catalog_id>/unassign")
class StoreCatalogUnassign(MethodView):
    """
    Clase para desasignar productos y disponibilidad de un catálogo en una tienda.

    Métodos:
        - patch: Elimina productos y horarios de disponibilidad de un catálogo específico en una tienda.
    """

    decorators = [jwt_required()]

    @validate_access("/store-catalogs", "update")
    @api_bp.arguments(StoreCatalogSchema)
    def patch(self, data: StoreCatalogSchema, store_id: str, catalog_id: str):
        """
        Desasigna productos de un catálogo en una tienda.

        Args:
            store_id (str): ID de la tienda.
            catalog_id (str): ID del catálogo

        Request Body:
            - products (list): Lista de ObjectId de productos a eliminar.

        Returns:
            JSON: Mensaje de éxito si se actualizó correctamente.
        """
        try:
            product_ids = [ObjectId(pid) for pid in data.get("products", [])]

            store = mongo.db.stores.find_one({"_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"error": ["Store not found"]}, "Not Found")

            catalogs = store.get("catalogs", [])
            catalog_found = next((c for c in catalogs if c["_id"] == ObjectId(catalog_id)), None)

            if not catalog_found:
                return format_response(400, {"not-found": ["Catalog not found"]}, "Bad Request")
            
            # Remover los productos especificados
            catalog_found["products"] = list(set(catalog_found["products"]) - set(product_ids))

            # Guardar los cambios en la DB
            mongo.db.stores.update_one({"_id": ObjectId(store_id)}, {"$set": {"catalogs": catalogs}})

            return format_response(200, {"message": "Products removed from catalog successfully"}, "Success")

        except Exception as e:
            return format_response(500, {"error": [f"Error unassigning product from catalog: {str(e)}"]}, "Internal Server Error")