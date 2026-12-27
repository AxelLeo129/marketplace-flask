from marshmallow import Schema, fields

from app.utils.json import validate_object_id


class DashboardSummaryRequestSchema(Schema):
    """
    Parámetros del resumen del panel.

    Atributos:
        - `store_id` (str, opcional): Limita el resumen a una tienda. Sin él se
          usan todas las tiendas a las que el usuario tiene acceso.
    """
    store_id = fields.Str(validate=validate_object_id)
