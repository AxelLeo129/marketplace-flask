from marshmallow import Schema, fields, validate
from app.schemas.carts import CartItemSchema
from app.schemas.common import PagedListRequestSchema
from app.utils.json import validate_object_id
from app.schemas.enums import OrderType 


class CreateOrderSchema(Schema):
    """Esquema para la creación de una orden."""
    cart = fields.List(fields.Nested(CartItemSchema), required=True) # Carrito de compras
    coupon_code = fields.Str() # Código de cupón
    address = fields.Str(validate=validate_object_id)  # ID de la dirección de envío
    store = fields.Str(validate=validate_object_id, required=True)  # ID de la tienda 
    order_type = fields.Enum(OrderType, by_value=True)

class UpdateOrderStatusSchema(Schema):
    """Esquema para actualizar el estado de una orden."""
    status = fields.Str(required=True)
    rejection_reason = fields.Str()  # Motivo de rechazo (opcional)


class ListOrdersRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de busqueda al listar todas las páginas.

    Campos:
        - `search` (str, opcional): Permite buscar productos por nombre.
    """
    search = fields.Str()

class HistoryOrderRequestSchema(ListOrdersRequestSchema):
    """
    Esquema para las opciones de busqueda al listar todas las páginas.

    Campos:
        - `start_date` (str, requerido): Fecha de inicio.
        - `end_date` (str, requerido): Fecha de fin.
    """
    start_date = fields.DateTime(required=True)
    end_date = fields.DateTime(required=True)