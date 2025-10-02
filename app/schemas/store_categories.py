from marshmallow import Schema, fields
from app.schemas.common import PagedListRequestSchema
from app.utils.json import validate_object_id

class BaseStoreCategorySchema(Schema):
    """
    Esquema base para las categorías de tiendas.
    """
    name = fields.Str(required=True)
    order = fields.Int(required=True)

class StoreCategorySchema(Schema):
    """
    Esquema para asignar productos a una categoría en una tienda.
    """
    products = fields.List(fields.Str(required=True, validate=validate_object_id))

class ListCategoryRequestSchema(PagedListRequestSchema):
    """
    Esquema para listar las categorías de tiendas.
    """
    page = fields.Int(required=False)
    per_page = fields.Int(required=False)
    search = fields.Str()
    product_name = fields.Str()
    has_offer = fields.Bool()
    is_new= fields.Bool()
    lat=fields.Float()
    lng=fields.Float()
    radius=fields.Int()