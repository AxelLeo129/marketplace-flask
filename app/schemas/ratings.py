from marshmallow import Schema, fields, validate
from app.schemas.common import PagedListRequestSchema
from app.utils.json import validate_object_id

class RatingSchema(Schema):
    """
    Esquema base para la creación y validación de datos de una calificación.
    """
    rating = fields.Float(required=True, validate=validate.Range(min=1, max=5))
    comment = fields.Str()
    store_id = fields.Str(required=True)
    order_id = fields.Str(required=True, validate=validate_object_id)

class ListRatingRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de paginación y búsqueda al listar calificaciones.

    Este esquema hereda de `PagedListRequestSchema` e introduce nuevos filtros
    para realizar búsquedas más específicas.

    Campos:
        - `store_id` (str, opcional): Permite buscar calificaciones por ID de tienda.
    """
    store_id = fields.Str(required=False, validate=validate_object_id)
    rating_min = fields.Int()
    rating_max = fields.Int()
