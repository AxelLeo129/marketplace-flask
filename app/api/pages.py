import re
from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.schemas.common import EntityDeletedResponseSchema
from app.schemas.pages import EditPageSchema, ListPageRequestSchema, ListPagesAllRequestSchema, PageSchema
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app import mongo
from app.utils.response import format_response
from . import api_bp

@api_bp.route("/pages")
class Pages(MethodView):
    """
    Clase que gestiona las operaciones a nivel de colección para recursos de tipo página.

    Métodos:
        - get: Retorna una lista paginada de páginas según los filtros especificados.
        - post: Crea una nueva página en la colección.
    """
    decorators = [jwt_required()]

    @validate_access("/pages", "read")
    @api_bp.arguments(ListPageRequestSchema, location="query")
    def get(self, pagination_options: ListPageRequestSchema):
        """
        Recupera una lista paginada de páginas.

        Args:
            pagination_options (ListPageRequestSchema): Opciones de paginación y filtros.

        Returns:
            JSON: Una respuesta con las páginas encontradas, total de elementos, páginas, etc.
        """
        # Paginación
        page = int(pagination_options.get("page", 1))
        per_page = int(pagination_options.get("per_page", 10))
        skip = (page - 1) * per_page

        # Búsqueda
        search: str = pagination_options.get("search")
        filter_criteria = {"_deleted": {"$ne": True}}
        if search:
            regex = {"$regex": re.escape(search), "$options": "i"}
            filter_criteria["$and"] = [{"name": regex}]

        # Ordenamiento
        sort_by = pagination_options.get("sort_by") or "created_at"
        sort_order = pagination_options.get("sort_order") or SortOrder.DESC
        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC
        sort_direction = sort_order.value

        # Etapas de agregación
        pipeline = [
            {"$match": filter_criteria},
            {"$facet": {
                "totalData": [
                    {"$sort": {sort_by: sort_direction}},
                    {"$skip": skip},
                    {"$limit": per_page}
                ],
                "totalCount": [{"$count": "count"}]
            }},
            {"$project": {
                "totalData.password": 0,
                "totalData.pipeline_data": 0
            }}
        ]

        # Ejecutar agregación
        results = list(mongo.db.pages.aggregate(pipeline))
        data = results[0] if results else {}
        pages = oid_to_string(data.get("totalData", []))
        total_count = data.get("totalCount", [{}])[0].get("count", 0)
        total_pages = (total_count + per_page - 1) // per_page

        # Respuesta final
        return format_response(200, {
            "items": pages,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page
        }, "Pages retrieved successfully")

    @validate_access("/pages", "create")
    @api_bp.arguments(PageSchema)
    def post(self, page: PageSchema):
        """
        Crea una nueva página en la colección.

        Args:
            page (PageSchema): Datos de la página a crear.

        Returns:
            JSON: Mensaje de éxito y el ID de la página creada.
        """
        page["created_at"] = now()
        page["created_by"] = get_jwt_identity()
        page["enabled"] = True

        result = mongo.db.pages.insert_one(page)

        return format_response(201, {"entity_id": str(result.inserted_id)}, "Page created successfully")

@api_bp.route("/pages/<string:page_id>")
class Page(MethodView):
    """
    Clase que gestiona las operaciones a nivel de documento para recursos de tipo página.

    Métodos:
        - get: Recupera una página específica por su ID.
        - patch: Actualiza una página existente.
        - delete: Elimina una página permanentemente.
    """
    decorators = [jwt_required()]

    @validate_access("/pages", "read")
    def get(self, page_id: str):
        """
        Recupera una página específica por su ID.

        Args:
            page_id (str): ID de la página a recuperar.

        Returns:
            JSON: Datos de la página.
        """
        page = mongo.db.pages.find_one({"_id": ObjectId(page_id), "enabled": True})
        if not page:
            return format_response(404, {"not-found": "Page not found"}, "Entity not found")
        return format_response(200, oid_to_string(page), "Page retrieved successfully")
    
    @validate_access("/pages", "update")
    @api_bp.arguments(EditPageSchema)
    def patch(self, page: EditPageSchema, page_id: str):
        """
        Actualiza una página existente.

        Args:
            page (EditPageSchema): Datos actualizados de la página.
            page_id (str): ID de la página a actualizar.

        Returns:
            JSON: Mensaje de éxito y los datos de la página actualizada.
        """
        if not mongo.db.pages.find_one({"_id": ObjectId(page_id), "_deleted": {"$ne": True}}):
            return format_response(404, {"not-found": "Page not found"}, "Entity not found")

        page["updated_at"] = now()
        page["updated_by"] = get_jwt_identity()
        mongo.db.pages.update_one({"_id": ObjectId(page_id)}, {"$set": page})
        updated_page = mongo.db.pages.find_one({"_id": ObjectId(page_id)})
        updated_page = oid_to_string(updated_page)
        
        return format_response(200, {"entity_id": page_id}, "Page updated successfully")
    
    @validate_access("/pages", "delete")
    @api_bp.response(200, EntityDeletedResponseSchema)
    def delete(self, page_id: str):
        """
        Elimina permanentemente una página.

        Args:
            page_id (str): ID de la página a eliminar.

        Returns:
            JSON: Mensaje de éxito o error si la página no existe.
        """
        if not mongo.db.pages.find_one({"_id": ObjectId(page_id), "_deleted": {"$ne": True}}):
            return format_response(404, {"not-found": "Page not found"}, "Entity not found")
        
        result = mongo.db.pages.delete_one({"_id": ObjectId(page_id)})

        if result.deleted_count > 0:
            return format_response(200, {"entity_id": page_id}, "Page deleted successfully")
        else:
            return format_response(404, {"not-found": "Page not found"}, "Entity not found")

@api_bp.route("/pages/all")
class AllResources(MethodView):
    """
    Clase que gestiona la recuperación de todos los recursos (páginas) sin paginación.

    Métodos:
        - get: Retorna una lista completa de recursos sin paginación.
    """
    decorators = [jwt_required()]

    @validate_access("/pages", "read")
    @api_bp.arguments(ListPagesAllRequestSchema, location="query")
    def get(self, pagination_options: ListPagesAllRequestSchema):
        """
        Recupera una lista de todos los recursos disponibles sin paginación.

        Args:
            search (str, opcional): Permite buscar páginas por nombre.

        Returns:
            JSON: Una respuesta con todos los recursos encontrados.
        """
        search = pagination_options.get("search", None)
        sort_by = pagination_options.get("sort_by", "created_at")
        sort_order = pagination_options.get("sort_order", SortOrder.DESC)

        # Filtro base para recursos activos
        filter = {"_deleted": {"$ne": True}}

        # Aplicar búsqueda si se proporciona un término
        if search:
            regex_search = {"$regex": re.escape(search), "$options": "i"}
            filter["name"] = regex_search

        # Obtener recursos de la base de datos
        pages = list(mongo.db.pages.find(filter, {"password": 0, "pipeline_data": 0}).sort(sort_by, sort_order.value))

        return format_response(200, oid_to_string(pages), "Pages retrieved successfully")
