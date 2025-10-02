from marshmallow import Schema, fields
from app.schemas.common import PagedListRequestSchema, PagedListResponseSchema, SimpleResponseSchema
from app.utils.enums import SortOrder
from app.utils.json import validate_object_id

class PageSchema(Schema):
    """
    Esquema base para la creación y validación de datos de una página.

    Campos:
        - app (str): ID de la aplicación a la que pertenece la página. Debe ser un ObjectId válido.
        - pattern (str): Ruta de la página dentro de la aplicación.
        - name (str): Nombre de la página.
    """
    app = fields.Str(required=True, validate=validate_object_id)
    pattern = fields.Str(required=True)
    name = fields.Str(required=True)

class EditPageSchema(Schema):
    """
    Esquema para la actualización de datos de una página.

    Campos:
        - app (str, opcional): ID de la aplicación a la que pertenece la página. Debe ser un ObjectId válido.
        - pattern (str, opcional): Ruta actualizada de la página.
        - name (str, opcional): Nombre actualizado de la página.
    """
    app = fields.Str(validate=validate_object_id)
    pattern = fields.Str()
    name = fields.Str()

class ListPageRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de paginación y búsqueda al listar páginas.

    Este esquema hereda de PagedListRequestSchema y no introduce nuevos campos.
    """
    pass

class ListPagesAllRequestSchema(Schema):
    """
    Esquema para las opciones de busqueda al listar todas las páginas.

    Campos:
        - `search` (str, opcional): Permite buscar productos por nombre.
    """
    search = fields.Str()
    sort_by = fields.Str()
    sort_order = fields.Enum(SortOrder)