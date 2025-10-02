from marshmallow import Schema, fields
from app.utils.json import validate_object_id

class OptionsSchema(Schema):
    """Esquema para las opciones de un producto."""
    _id = fields.Str(required=True, validate=validate_object_id)
    quantity = fields.Int(required=True, validate=lambda x: x > 0)

class CartSideSchema(Schema):
    """Esquema para los acompañantes seleccionados dentro de un producto."""
    side_id = fields.Str(required=True, validate=validate_object_id)
    options = fields.List(fields.Nested(OptionsSchema), required=True)

class CartItemSchema(Schema):
    """Esquema para los productos dentro del carrito de compras."""
    product_id = fields.Str(required=True, validate=validate_object_id)
    quantity = fields.Int(required=True, validate=lambda x: x > 0)
    sides = fields.List(fields.Nested(CartSideSchema), required=True)
