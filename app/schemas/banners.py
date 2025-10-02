from marshmallow import Schema, fields
from app.schemas.common import PagedListRequestSchema
from app.utils.json import validate_object_id

class BannerSchema(Schema):
    """
    Esquema base para la creación y validación de datos de un banner.

    Campos:
        - name (str): Nombre del banner.
        - description (str): Descripción del banner.
        - store_id (str): ID de la tienda a la que pertenece el banner. Debe ser un ObjectId válido.
        - thumbnail_url (str): URL de la imagen del banner.
    """
    name = fields.Str(required=True)
    description = fields.Str(required=True)
    store_id = fields.Str(required=True, validate=validate_object_id)
    thumbnail_url = fields.Str(required=True)
    
class EditBannerSchema(Schema):
    """
    Esquema para la actualización de datos de un banner.

    Campos:
        - name (str, opcional): Nombre actualizado del banner.
        - description (str, opcional): Descripción actualizada del banner.
        - thumbnail_url (str, opcional): URL actualizada de la imagen del banner.
    """
    name = fields.Str()
    description = fields.Str()
    thumbnail_url = fields.Str()
    enabled = fields.Boolean()
    store_id = fields.Str()

class ListBannerRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de paginación y búsqueda al listar banners.

    Este esquema hereda de `PagedListRequestSchema` e introduce nuevos filtros
    para realizar búsquedas más específicas.

    Campos:
        - `store_id` (str, obligatorio): ID de la tienda a la que pertenecen los banners. Debe ser un ObjectId válido.
        - `page` (int) No. de página para la paginación.
        - `per_page` (int) No. documentos por página.
    """
    store_id  = fields.Str(validate=validate_object_id, required=False)
    page      = fields.Int(required=False)
    per_page  = fields.Int(required=False)