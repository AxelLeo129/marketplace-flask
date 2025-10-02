from marshmallow import Schema, fields, validate

from app.schemas.common import PagedListRequestSchema

class CouponSchema(Schema):
    """
    Esquema para la creación y validación de cupones.

    Campos:
        - type (str): "fixed" o "percentage".
        - value (float): Valor del descuento.
        - max_discount (float, opcional): Monto máximo de descuento.
        - start_date (datetime): Fecha de inicio.
        - end_date (datetime): Fecha de fin.
        - max_uses (int): Máximo número de usos del cupón.
        - multiple_uses_per_user (bool): Permite múltiples usos por usuario.
        - min_order_value (float, opcional): Valor mínimo de compra.
        - scope (str): "global" o "code".
        - code (str): Código único del cupón.
    """
    type = fields.Str(required=True, validate=validate.OneOf(["fixed", "percentage"]))
    value = fields.Decimal(places=2, required=True, validate=validate.Range(min=0))
    max_discount = fields.Decimal(places=2, validate=validate.Range(min=0))
    start_date = fields.DateTime(required=True)
    end_date = fields.DateTime(required=True)
    max_uses = fields.Int(required=True, validate=validate.Range(min=1))
    multiple_uses_per_user = fields.Bool(required=True)
    min_order_value = fields.Decimal(places=2, validate=validate.Range(min=0))
    scope = fields.Str(required=True, validate=validate.OneOf(["global", "code"]))
    code = fields.Str(required=True, validate=validate.Length(min=3, max=20))
    
class EditCouponSchema(Schema):
    """
    Esquema para la actualización de cupones.
    """
    type = fields.Str(validate=validate.OneOf(["fixed", "percentage"]))
    value = fields.Decimal(places=2, validate=validate.Range(min=0))
    max_discount = fields.Decimal(places=2, validate=validate.Range(min=0))
    start_date = fields.DateTime()
    end_date = fields.DateTime()
    max_uses = fields.Int(validate=validate.Range(min=1))
    multiple_uses_per_user = fields.Bool()
    min_order_value = fields.Decimal(places=2, validate=validate.Range(min=0))
    scope = fields.Str(validate=validate.OneOf(["global", "code"]))
    code = fields.Str(validate=validate.Length(min=3, max=20))
    enabled = fields.Bool()

class ListCouponSchema(PagedListRequestSchema):
    """
    Esquema para la lista de cupones con paginación y búsqueda.
    """
    page = fields.Int(required=False)
    per_page = fields.Int(required=False)
    search = fields.Str(required=False)
    scope = fields.Str(validate=validate.OneOf(["global", "code"]), required=False)
