from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from bson import ObjectId
from app import mongo
from app.utils.decorators import validate_access
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.enums import SortOrder
from app.utils.response import format_response
from app.schemas.banners import BannerSchema, EditBannerSchema, ListBannerRequestSchema
from . import api_bp

@api_bp.route("/banners")
class Banner(MethodView):
    """
    Clase que gestiona las operaciones para banners.

    Métodos:
        - get: Retorna la lista de banners de una tienda específica.
        - post: Crea un nuevo banner en la tienda, con un máximo de 5.
    """
    decorators = [jwt_required()]

    @validate_access("/banners", "read")
    @api_bp.arguments(ListBannerRequestSchema, location="query")
    def get(self, query_params):
        """
        Obtiene los banners de una tienda específica.

        Args:
            query_params (dict): Parámetros de consulta, debe incluir `store_id`.

        Returns:
            JSON: Lista de banners de la tienda.
        """
        store_id = query_params.get("store_id")
        filter_criteria = {"_deleted": {"$ne": True}}
        
        if store_id:
            filter_criteria["store_id"] = ObjectId(store_id)

        page = query_params.get("page")
        per_page = query_params.get("per_page")
        sort_by = query_params.get("sort_by") or "created_at"
        sort_order = query_params.get("sort_order") or SortOrder.DESC

        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC  # Fallback

        sort_direction = sort_order.value

        if page is not None and per_page is not None:
            page     = max(int(page), 1)
            per_page = max(int(per_page), 1)

            pipeline = [
                { "$match": filter_criteria },
                { "$sort": { sort_by: sort_direction } },
                { "$facet": {
                    "data":      [{ "$skip": (page - 1) * per_page }, { "$limit": per_page }],
                    "totalCount":[{ "$count": "count" }]
                }}
            ]
            agg_results = list(mongo.db.banners.aggregate(pipeline))

            # Extraer datos
            items       = oid_to_string(agg_results[0]["data"])
            total_count = agg_results[0]["totalCount"][0]["count"] if agg_results[0]["totalCount"] else 0
            total_pages = (total_count + per_page - 1) // per_page

            return format_response(200, {
                "items":        items,
                "total_items":  total_count,
                "total_pages":  total_pages,
                "current_page": page,
                "per_page":     per_page
            }, "Banners retrieved successfully")

        banners = list(mongo.db.banners.find(filter_criteria).sort(sort_by, sort_direction))

        return format_response(200, {"items": banners}, "Banners retrieved successfully")

    @validate_access("/banners", "create")
    @api_bp.arguments(BannerSchema)
    def post(self, banner_data: BannerSchema):
        """
        Crea un nuevo banner en la tienda, asegurando que no supere el límite de 5 banners.

        Args:
            banner_data (BannerSchema): Datos del banner.

        Returns:
            JSON: Mensaje de éxito o error si se excede el límite de banners.
        """
        try:
            store_id = banner_data["store_id"]

            # Verificar si la tienda ya tiene 5 banners
            banner_count = mongo.db.banners.count_documents({"store_id": ObjectId(store_id), "_deleted": {"$ne": True}})
            if banner_count >= 5:
                return format_response(400, {"error": ["Max 5 banners allowed per store"]}, "Bad Request")

            new_banner = {
                "name": banner_data["name"],
                "description": banner_data["description"],
                "store_id": ObjectId(store_id),
                "thumbnail_url": banner_data["thumbnail_url"],
                "created_at": now(),
                "created_by": get_jwt_identity(),
                "enabled": True,
                "_deleted": False
            }

            result = mongo.db.banners.insert_one(new_banner)
            return format_response(201, {"entity_id": str(result.inserted_id)}, "Banner created successfully")

        except Exception as e:
            return format_response(500, {"error": [f"Error creating banner: {str(e)}"]}, "Internal Server Error")

@api_bp.route("/banners/<string:banner_id>")
class Banners(MethodView):
    """
    Clase que maneja operaciones sobre un banner específico.

    Métodos:
        - patch: Actualiza un banner.
        - delete: Elimina un banner.
    """
    decorators = [jwt_required()]

    @validate_access("/banners", "read")
    def get(self, banner_id: str):
        """
        Recupera un producto específico por su ID.

        Args:
            banner_id (str): ID del producto a recuperar.

        Returns:
            JSON: Datos del banner.
        """
        banner = mongo.db.banners.find_one({"_id": ObjectId(banner_id), "_deleted": {"$ne": True}})
        if not banner:
            return format_response(404, {"not-found": "Banner not found"}, "Entity not found")
        return format_response(200, oid_to_string(banner), "Banner retrieved successfully")

    @validate_access("/banners", "update")
    @api_bp.arguments(EditBannerSchema)
    def patch(self, banner_data: EditBannerSchema, banner_id: str):
        """
        Actualiza un banner específico.

        Args:
            banner_data (EditBannerSchema): Datos a actualizar.
            banner_id (str): ID del banner.

        Returns:
            JSON: Mensaje de éxito.
        """
        try:
            existing_banner = mongo.db.banners.find_one({"_id": ObjectId(banner_id), "_deleted": {"$ne": True}})
            if not existing_banner:
                return format_response(404, {"error": ["Banner not found"]}, "Not Found")

            # Actualizar datos
            update_fields = {
                "name": banner_data.get("name", existing_banner["name"]),
                "description": banner_data.get("description", existing_banner["description"]),
                "thumbnail_url": banner_data.get("thumbnail_url", existing_banner["thumbnail_url"]),
                "enabled": banner_data.get("enabled", existing_banner["enabled"]),
                "store_id": ObjectId(banner_data.get("store_id", existing_banner["store_id"])) 
            }

            result = mongo.db.banners.update_one({"_id": ObjectId(banner_id)}, {"$set": update_fields})

            if result.modified_count > 0:
                return format_response(200, {"entity_id": banner_id}, "Banner updated successfully")
            else:
                return format_response(200, {"entity_id": banner_id}, "No changes made to the banner")

        except Exception as e:
            return format_response(500, {"error": [f"Error updating banner: {str(e)}"]}, "Internal Server Error")

    @validate_access("/banners", "delete")
    def delete(self, banner_id):
        """
        Elimina un banner específico.

        Args:
            banner_id (str): ID del banner.

        Returns:
            JSON: Mensaje de éxito.
        """
        try:
            existing_banner = mongo.db.banners.find_one({"_id": ObjectId(banner_id)})
            if not existing_banner:
                return format_response(404, {"error": ["Banner not found"]}, "Not Found")

            result = mongo.db.banners.update_one({"_id": ObjectId(banner_id)}, {"$set": {"_deleted": True}})

            if result.modified_count > 0:
                return format_response(200, {"entity_id": banner_id}, "Banner deleted successfully")
            else:
                return format_response(404, {"not-found": "Banner not found"}, "Entity not found")

        except Exception as e:
            return format_response(500, {"error": [f"Error deleting banner: {str(e)}"]}, "Internal Server Error")
