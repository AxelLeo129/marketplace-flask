from marshmallow import Schema, fields
from app.schemas.common import PagedListRequestSchema
from app.utils.enums import SortOrder
from app.utils.json import validate_object_id

class AvailabilitySchema(Schema):
    """
    Esquema para los tiempos de disponibilidad de un catálogo.
    """
    day = fields.Str(required=True)
    start = fields.Int(required=True)
    end = fields.Int(required=True)

class BaseStoreCatalogSchema(Schema):
    """
    Esquema base para los catálogos de tiendas.
    """
    name = fields.Str()
    availability = fields.List(fields.Nested(AvailabilitySchema), metadata={"description": "Tiempos en minutos de disponibilidad"})

class StoreCatalogSchema(Schema):
    """
    Esquema para asignar productos a un catálogo en una tienda.
    """
    products = fields.List(fields.Str(validate=validate_object_id, required=True))

class ListCatalogRequestSchema(PagedListRequestSchema):
    """
    Esquema para listar los catálogos de tiendas.
    """
    category_search = fields.Str()
    product_search = fields.Str()
    has_offer = fields.Bool()
    is_new = fields.Bool()

class AdminListCatalogRequestSchema(PagedListRequestSchema):
    """
    Esquema para listar los catálogos de tiendas.
    """
    search = fields.Str()

class GetCatalogRequestSchema(Schema):
    """
    Esquema para listar los catálogos de tiendas.
    """
    name = fields.Str()
    is_new = fields.Bool()
    has_offer = fields.Bool()
    sort_by = fields.Str()
    sort_order = fields.Enum(SortOrder)