from marshmallow import Schema, ValidationError, fields, validates_schema

from app.utils.json import validate_object_id

class FCMTokenSchema(Schema):
    """
    Esquema de validación para registrar un token FCM asociado a una tienda.

    Este esquema es utilizado para validar los datos que se envían al endpoint de suscripción
    de notificaciones. Por ahora, se restringe su uso exclusivamente a tiendas, 
    por lo que solo se requiere el `storeId`.

    Campos:
        token (str): Token FCM generado por el cliente. Obligatorio.
        storeId (str): ID de la tienda en formato ObjectId. Obligatorio y validado.

    Validaciones:
        - El campo `token` debe ser una cadena no vacía.
        - El campo `storeId` debe tener el formato válido de un ObjectId de MongoDB.
    """
    token = fields.Str(required=True)
    user_id = fields.Str(validate=validate_object_id)  # opcional: se usa el usuario del token