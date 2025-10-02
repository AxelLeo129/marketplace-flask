from bson import ObjectId
from app.schemas.roles import ListRoleRequestSchema, EditRoleSchema
from app.utils.api import get_paginated_results_from_collection
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app.utils.response import format_response
from . import api_bp
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import mongo

@api_bp.route("/roles")
class Roles(MethodView):
    """
    Controlador para operaciones relacionadas con roles.

    Esta clase proporciona métodos para listar roles con soporte para paginación.

    Decoradores:
        - `@role_required(Role.SYSTEM_ADMIN.value)`: Requiere que el usuario tenga el rol de administrador del sistema.
        - `@jwt_required()`: Requiere autenticación mediante un token JWT.

    Métodos:
        - `get`: Recupera una lista de roles con paginación.

    Rutas:
        - GET `/roles`: Recupera los roles con opciones de filtrado y paginación.
    """
    decorators = [jwt_required()]

    @validate_access("/roles", "read")
    @api_bp.arguments(ListRoleRequestSchema, location="query")
    def get(self, pagination_options: ListRoleRequestSchema):
        """
        Recupera una lista paginada de roles.

        Args:
            pagination_options (ListRoleRequestSchema): Diccionario con opciones de filtrado y paginación. 
                Incluye:
                - `page` (int): Página solicitada.
                - `per_page` (int): Cantidad de registros por página.
                - `sort_by` (str): Campo por el que se ordenarán los resultados.
                - `sort_order` (str): Orden ascendente o descendente.

        Returns:
            Response: Objeto JSON con la lista paginada de roles y el código de estado HTTP 200.

        Ejemplo de respuesta:
            HTTP/1.1 200 OK
            {
                "items": [
                    {
                        "_id": "64b5f2f2d4f5a1a1a1a1a1c4",
                        "name": "Administrator",
                        "description": "System administrator role."
                    },
                    ...
                ],
                "total_items": 25,
                "total_pages": 3,
                "current_page": 1,
                "per_page": 10
            }
        """
        pagination_options.setdefault("sort_by", "created_at")
        pagination_options.setdefault("sort_order", SortOrder.DESC)
        # Default values for pagination
        roles = get_paginated_results_from_collection(
            mongo=mongo, pagination_options=pagination_options, collection="roles"
        )
        return format_response(200, roles, "Roles retrieved successfully")

@api_bp.route("/roles/<string:role_id>")
class Role(MethodView):
    """
    Controlador para operaciones CRUD de un rol específico.

    Esta clase proporciona métodos para recuperar y actualizar un rol específico.

    Decoradores:
        - `@role_required(Role.SYSTEM_ADMIN.value)`: Requiere que el usuario tenga el rol de administrador del sistema.
        - `@jwt_required()`: Requiere autenticación mediante un token JWT.

    Métodos:
        - `get`: Recupera los datos de un rol específico.
        - `patch`: Actualiza los datos de un rol específico.

    Rutas:
        - GET `/roles/<role_id>`: Recupera la información de un rol.
        - PATCH `/roles/<role_id>`: Actualiza los datos de un rol.
    """
    decorators = [jwt_required()]

    @validate_access("/roles", "read")
    def get(self, role_id: str):
        """
        Recupera los datos de un rol específico.

        Args:
            role_id (str): Identificador único del rol en la base de datos.

        Returns:
            Response: Objeto JSON con los datos del rol y el código de estado HTTP 200.

        Ejemplo de respuesta:
            HTTP/1.1 200 OK
            {
                "_id": "64b5f2f2d4f5a1a1a1a1a1c4",
                "name": "Administrator",
                "description": "System administrator role."
            }
        """
        role = mongo.db.roles.find_one({"_id": ObjectId(role_id)})
        return format_response(200, role, "Role retrieved successfully")
    
    @validate_access("/roles", "update")
    @api_bp.arguments(EditRoleSchema)
    def patch(self, role_data: EditRoleSchema, role_id: str):
        """
        Actualiza los datos de un rol específico.

        Args:
            role_data (EditRoleSchema): Datos del rol a actualizar.
            role_id (str): ID del rol a modificar.

        Returns:
            JSON: Mensaje de éxito si se actualiza correctamente.
        """
        try:
            # Buscar el rol existente
            role_stored = mongo.db.roles.find_one({"_id": ObjectId(role_id), "_deleted": {"$ne": True}})
            if not role_stored:
                return format_response(404, {"not-found": "Role not found"}, "Entity not found")

            # Extraer datos actuales
            existing_pages = role_stored.get("pages", [])

            # Convertir páginas existentes en un diccionario para búsqueda rápida
            role_pages_dict = {p["_id"]: p for p in existing_pages}

            updated_pages = []  # Nueva lista de páginas actualizadas
            for page in existing_pages:
                page_id = page["_id"]

                # Si la página ya existe, reemplazarla completamente
                if page_id in role_pages_dict:
                    updated_pages = [p for p in updated_pages if p["_id"] != page_id]  # Elimina la existente

                # Agregar la nueva página (ya sea reemplazada o nueva)
                updated_pages.append(page)

            # Construir datos actualizados
            updated_role = {
                "updated_at": now(),
                "updated_by": get_jwt_identity(),
                "pages": updated_pages,
                "name": role_data.get("name", role_stored["name"]),
                "all_stores": role_data.get("all_stores", role_stored["all_stores"]),
                "description": role_data.get("description", role_stored["description"])
            }

            # Aplicar cambios en la base de datos
            mongo.db.roles.update_one({"_id": ObjectId(role_id)}, {"$set": updated_role})

            return format_response(200, {"entity_id": role_id}, "Role updated successfully")

        except Exception as e:
            return format_response(500, {"error": [f"Error updating role: {str(e)}"]}, "Internal Server Error")
