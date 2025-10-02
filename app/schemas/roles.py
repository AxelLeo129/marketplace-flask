from marshmallow import Schema, fields
from app.utils.json import validate_object_id
from app.schemas.common import PagedListRequestSchema

class RolePageResourceSchema(Schema):
    """
    Esquema para definir los permisos de un recurso asociado a un rol.
    
    Atributos:
        all (str): Tipo de permiso (e.g., "all", "read", "create", "update", "delete").
        read (bool): Permiso de lectura.
        create (bool): Permiso de creación.
        update (bool): Permiso de actualización.
        delete (bool): Permiso de eliminación.

    Ejemplo:
        {
            "all": "all",
            "read": true,
            "create": false,
            "update": true,
            "delete": false
        }
    """
    all = fields.Str()
    read = fields.Bool()
    create = fields.Bool()
    update = fields.Bool()
    delete = fields.Bool()

class RolePageSchema(Schema):
    """
    Esquema para definir los recursos asociados a una página de un rol.

    Atributos:
        _id (str): ID de la página.
        name (str): Nombre de la página.
        resources (list[RolePageResourceSchema]): Lista de recursos asociados a la página.

    Validaciones:
        - `_id` debe ser un ID de objeto válido.
    
    Ejemplo:
        {
            "_id": "64b5f2f2d4f5a1a1a1a1a1c4",
            "name": "Orders",
            "resources": {"all": "all", "read": true, "create": false, "update": true, "delete": false}
        }
    """
    _id = fields.Str(required=True, validate=validate_object_id)
    name = fields.Str(required=True)
    resources = fields.Nested(RolePageResourceSchema, required=True)

class EditRoleSchema(Schema):
    """
    Esquema para editar un rol.

    Atributos:
        name (str): Nombre del rol.
        description (str): Descripción del rol.
        pages (list[RolePageSchema]): Lista de páginas y recursos asociados al rol.
        all_stores (bool): Indica si se lista todas las tiendas.
    
    Ejemplo:
        {
            "name": "Administrator",
            "description": "System administrator role.",
            "pages": [
                {
                    "_id": "64b5f2f2d4f5a1a1a1a1a1c4",
                    "name": "Orders",
                    "all_stores": false,
                    "resources": {"all": "all", "read": true, "create": false, "update": true, "delete": false}
                }
            ]
        }
    """
    name = fields.Str()
    description = fields.Str()
    pages = fields.List(fields.Nested(RolePageSchema))
    all_stores = fields.Bool()

class ListRoleRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de filtrado y paginación al listar roles.

    Hereda:
        PagedListRequestSchema: Incluye parámetros comunes como `page`, `per_page`, `sort_by`, `sort_order`.

    Ejemplo:
        {
            "page": 1,
            "per_page": 10,
            "sort_by": "name",
            "sort_order": "asc"
        }
    """
    pass