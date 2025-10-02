import re
from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.schemas.common import EntityDeletedResponseSchema
from app.schemas.products import (
    EditProductSchema, ListProductRequestSchema, 
    ProductSchema
)
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app.utils.response import format_response
from app import mongo
from app.utils.utilities import convert_decimal_to_float
from . import api_bp

@api_bp.route("/products")
class Products(MethodView):
    """
    Clase que gestiona las operaciones a nivel de colección para productos.

    Métodos:
        - get: Retorna una lista paginada de productos según los filtros especificados.
        - post: Crea un nuevo producto en la colección con imagen en AWS S3.
    """
    decorators = [jwt_required()]

    @validate_access("/products", "read")
    @api_bp.arguments(ListProductRequestSchema, location="query")
    def get(self, pagination_options: ListProductRequestSchema):
        """
        Recupera una lista paginada de productos con opción de búsqueda por nombre.

        Args:
            pagination_options (ListProductRequestSchema): Opciones de paginación y filtros.

        Returns:
            JSON: Lista de productos con paginación.
        """
        sort_by = pagination_options.get("sort_by") or "created_at"
        sort_order = pagination_options.get("sort_order") or SortOrder.DESC
        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC
        sort_direction = sort_order.value

        filter = {"_deleted": {"$ne": True}}

        search: str = pagination_options.get("search")
        if search:
            regex_search = {"$regex": re.escape(search), "$options": "i"}
            filter["name"] = regex_search

        # Comprobamos si se pidió paginación
        page = pagination_options.get("page")
        per_page = pagination_options.get("per_page")

        # Si falta alguno de los dos, devolvemos todo
        if page is None or per_page is None:
            all_products = list(
                mongo.db.products.find(filter, {"password": 0, "pipeline_data": 0})
                .sort(sort_by, sort_direction)
            )
            return format_response(
                200,
                {"items": oid_to_string(all_products)},
                "Products retrieved successfully (no pagination)"
            )

        # De lo contrario, hacemos paginación clásica
        page = int(page)
        per_page = int(per_page)
        skip = (page - 1) * per_page

        pipeline = [
            {"$match": filter},
            {"$sort": {sort_by: sort_direction}},
            {"$facet": {
                "totalData": [{"$skip": skip}, {"$limit": per_page}],
                "totalCount": [{"$count": "count"}]
            }},
        ]

        results = list(mongo.db.products.aggregate(pipeline))
        products = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        return format_response(200, {
            "items": products,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Products retrieved successfully")

    @validate_access("/products", "create")
    @api_bp.arguments(ProductSchema)
    def post(self, product_data: ProductSchema):
        """
        Crea un nuevo producto en la base de datos con imagen en AWS S3.

        Args:
            product_data (ProductSchema): Datos del producto recibidos en la solicitud.

        Returns:
            JSON: Mensaje de éxito y el ID del producto creado.
        """
        try:
            product_data = convert_decimal_to_float(product_data)
            
            new_product = {
                **product_data,
                "created_at": now(),
                "created_by": get_jwt_identity(),
                "has_offer": product_data.get("has_offer", False),
                "is_new": True,
                "enabled": True,
                "_deleted": False
            }
            result = mongo.db.products.insert_one(new_product)

            return format_response(201, {"entity_id": str(result.inserted_id)}, "Product created successfully")
        except Exception as e:
            return format_response(500, {"general": [f"Error creating product: {str(e)}"]}, "Internal Server Error")

@api_bp.route("/products/<string:product_id>")
class Product(MethodView):
    """
    Clase que gestiona las operaciones a nivel de documento para productos.

    Métodos:
        - get: Recupera un producto específico por su ID.
        - patch: Actualiza un producto con imagen en AWS S3.
        - delete: Eliminado lógico del producto.
    """
    decorators = [jwt_required()]

    @validate_access("/products", "read")
    @api_bp.response(200, ProductSchema)
    def get(self, product_id: str):
        """
        Recupera un producto específico por su ID.

        Args:
            product_id (str): ID del producto a recuperar.

        Returns:
            JSON: Datos del producto.
        """
        product = mongo.db.products.find_one({"_id": ObjectId(product_id), "_deleted": {"$ne": True}})
        if not product:
            return format_response(404, {"not-found": "Product not found"}, "Entity not found")
        return format_response(200, oid_to_string(product), "Product retrieved successfully")

    @validate_access("/products", "update")
    @api_bp.arguments(EditProductSchema)
    def patch(self, product_data: EditProductSchema, product_id: str):
        """
        Actualiza un producto existente con soporte de imagen en AWS S3.

        Args:
            product_data (EditProductSchema): Datos del producto a actualizar.
            product_id (str): ID del producto que se actualizará.

        Returns:
            JSON: Mensaje de éxito y el ID del producto actualizado.
        """
        try:
            existing_product = mongo.db.products.find_one({"_id": ObjectId(product_id), "_deleted": {"$ne": True}})
            if not existing_product:
                return format_response(404, {"not-found": "Product not found"}, "Entity not found")
        
            product_data = convert_decimal_to_float(product_data)

            if "sides" in product_data:
                for sides in product_data.get("sides", []):
                    sides["_id"] = ObjectId()
                    sides["options"] = [{"_id": ObjectId(), **option} for option in sides.get("options", [])]

            update_fields = {
                **product_data,
                "updated_at": now(),
                "updated_by": get_jwt_identity()
            }

            result = mongo.db.products.update_one({"_id": ObjectId(product_id)}, {"$set": update_fields})

            if result.modified_count > 0:
                return format_response(200, {"entity_id": product_id}, "Product updated successfully")
            else:
                return format_response(200, {"entity_id": product_id}, "No changes made to the product")
        except Exception as e:
            return format_response(500, {"general": [f"Error updating product: {str(e)}"]}, "Internal Server Error")

    @validate_access("/products", "delete")
    @api_bp.response(200, EntityDeletedResponseSchema)
    def delete(self, product_id: str):
        """
        Realiza un eliminado lógico de un producto.

        Args:
            product_id (str): ID del producto a eliminar.

        Returns:
            JSON: Mensaje de éxito o error si el producto no existe.
        """
        if not mongo.db.products.find_one({"_id": ObjectId(product_id), "_deleted": {"$ne": True}}):
            return format_response(404, {"not-found": "Product not found"}, "Entity not found")
        
        result = mongo.db.products.update_one({"_id": ObjectId(product_id)}, {"$set": {"_deleted": True}})

        if result.modified_count > 0:
            return format_response(200, {"entity_id": product_id}, "Product deleted successfully")
        else:
            return format_response(404, {"not-found": "Product not found"}, "Entity not found")
