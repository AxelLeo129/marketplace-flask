import re
from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.schemas.ratings import RatingSchema, ListRatingRequestSchema
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app import mongo
from . import api_bp
from app.utils.response import format_response 

@api_bp.route("/rating")
class Ratings(MethodView):
    """
    Clase para la creación y listado de calificaciones.
    """

    decorators = [jwt_required()]

    @validate_access("/ratings", "create")
    @api_bp.arguments(RatingSchema)
    def post(self, data: RatingSchema):
        try:
            customer = mongo.db.users.find_one({"email": get_jwt_identity(), "_deleted": {"$ne": True}})
            if not customer:
                return format_response(404, {"general": ["Customer not found"]}, "Not Found")
            
            store = mongo.db.stores.find_one({"_id": ObjectId(data["store_id"]), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"general": ["Store not found"]}, "Not Found")
            
            order = mongo.db.orders.find_one({"_id": ObjectId(data["order_id"]), "_deleted": {"$ne": True}})
            if not order:
                return format_response(404, {"general": ["Order not found"]}, "Not Found")
            
            order_exists = mongo.db.ratings.find_one({"order_id": order["_id"], "_deleted": {"$ne": True}})
            if order_exists:
                return format_response(400, {"general": ["Rating already exists for this order"]}, "Bad Request")

            if customer["_id"] != order["customer"]["_id"]:
                return format_response(403, {"general": ["You cannot rate this order"]}, "Forbidden")
            
            new_rating = {
                "comment": data.get("comment", None),
                "rating": data["rating"],
                "customer": {
                    "_id": customer["_id"],
                    "first_name": customer["first_name"],
                    "last_name": customer["last_name"],
                    "phone": customer["phone"],
                    "email": customer["email"]
                },
                "store":  {
                    "_id": store["_id"],
                    "name": store["name"]
                },
                "order_id": order["_id"],
                "created_at": now(),
                "date": now(),
                "_deleted": False,
                "enabled": False
            }

            result = mongo.db.ratings.insert_one(new_rating)
            result1 = mongo.db.orders.update_one(
                {"_id": ObjectId(data["order_id"]), "_deleted": {"$ne": True}},
                {"$set": {"rated": True}}
            )

            return format_response(201, {"entity_id": str(result.inserted_id)}, "Rating created successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error creating store: {str(e)}"]}, "Internal Server Error")
    
    @validate_access("/ratings", "read")
    @api_bp.arguments(ListRatingRequestSchema, location="query")
    def get(self, pagination_options: ListRatingRequestSchema):
        """
        Recupera una lista paginada de ratings con opción de filtro por tienda y rango de calificación.

        Args:
            pagination_options (ListRatingRequestSchema): Opciones de paginación y filtros.

        Returns:
            JSON: Lista paginada de ratings con total de elementos y páginas.
        """
        try:
            # Valores de paginación            
            page = int(pagination_options.get("page", 1))
            per_page = int(pagination_options.get("per_page", 10))
            search_store_id = pagination_options.get("store_id")            
            rating_min = pagination_options.get("rating_min")
            rating_max = pagination_options.get("rating_max")
            sort_by = pagination_options.get("sort_by") or "created_at"
            sort_order = pagination_options.get("sort_order") or SortOrder.DESC
            if isinstance(sort_order, str):
                try:
                    sort_order = SortOrder[sort_order.upper()]
                except KeyError:
                    sort_order = SortOrder.DESC
            sort_direction = sort_order.value

            # Calcular documentos a omitir
            skip = (page - 1) * per_page

            # Obtener usuario autenticado
            user_email = get_jwt_identity()
            user = mongo.db.users.find_one({"email": user_email, "_deleted": {"$ne": True}})
            if not user:
                return format_response(404, {"error": "User not found"}, "Not Found")

            # Obtener rol del usuario
            role = mongo.db.roles.find_one({"_id": ObjectId(user["role"])})
            if not role:
                return format_response(404, {"error": "Role not found"}, "Not Found")

            # Filtro base
            filter_criteria = {"_deleted": {"$ne": True}}

            # Si el usuario no tiene acceso a todas las tiendas, filtrar por sus tiendas asignadas
            #if not role.get("all_stores", False): <- Se comento esta linea por que hace que no se pueda hacer filtro por tienda de los ratings           
            user_stores = user.get("stores", [])
            if not user_stores:
                return format_response(200, {
                    "items": [],
                    "total_items": 0,
                    "total_pages": 0,
                    "current_page": page,
                    "per_page": per_page
                }, "No ratings found for this user")

            # Si el usuario proporciona un `store_id`, validar que esté en su lista de tiendas
            if search_store_id:                
                if ObjectId(search_store_id) not in [ObjectId(store) for store in user_stores]:                        
                    return format_response(403, {"error": "Access denied to this store"}, "Forbidden")

                # Si el usuario tiene acceso a la tienda específica, filtrar solo por ella                
                filter_criteria["store._id"] = ObjectId(search_store_id)                    
            else:
                # Si no filtra por una tienda, traer todas las tiendas a las que tiene acceso                
                filter_criteria["store._id"] = {"$in": [ObjectId(store) for store in user_stores]}                    

            # Aplicar filtro por rango de calificación si se proporciona
            if rating_min is not None or rating_max is not None:
                filter_criteria["rating"] = {}
                if rating_min is not None:
                    filter_criteria["rating"]["$gte"] = rating_min
                if rating_max is not None:
                    filter_criteria["rating"]["$lte"] = rating_max

            # Construir pipeline de agregación            
            pipeline = [
                {"$match": filter_criteria},
                {"$sort": {sort_by: sort_direction}},
                {"$facet": {
                    "totalData": [{"$skip": skip}, {"$limit": per_page}],
                    "totalCount": [{"$count": "count"}]
                }},
                {"$project": {"totalData": 1, "totalCount": 1}}
            ]

            # Ejecutar el pipeline
            results = list(mongo.db.ratings.aggregate(pipeline))

            # Extraer datos de los resultados
            ratings = oid_to_string(results[0]["totalData"]) if results else []
            total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
            total_pages = (total_count + per_page - 1) // per_page

            # Respuesta con paginación
            return format_response(200, {
                "items": ratings,
                "total_items": total_count,
                "total_pages": total_pages,
                "current_page": page,
                "per_page": per_page,
            }, "Ratings retrieved successfully")

        except Exception as e:
            return format_response(500, {"error": f"Error retrieving ratings: {str(e)}"}, "Internal Server Error")
