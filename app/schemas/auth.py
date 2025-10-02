from marshmallow import fields, Schema

class LoginSchema(Schema):
    """
    Esquema para validar los datos de inicio de sesión.

    Campos:
        - `email` (str, requerido): Correo electrónico del usuario.
        - `password` (str, requerido): Contraseña del usuario.
        - `app` (str, requerido): Identificador de la aplicación a la que el usuario intenta acceder.

    Uso:
        Este esquema se utiliza para validar los datos enviados al endpoint de inicio de sesión.

    Ejemplo de datos válidos:
        ```json
        {
            "email": "example@example.com",
            "password": "password123",
            "app": "web_app"
        }
        ```
    """
    email = fields.Str(required=True)
    password = fields.Str(required=True)
    app = fields.Str(required=True)

class AccessTokenSchema(Schema):
    """
    Esquema para representar un token de acceso.

    Campos:
        - `access_token` (str, requerido): Token de acceso generado para el usuario.

    Uso:
        Este esquema se utiliza en las respuestas de los endpoints que generan un token de acceso.

    Ejemplo de respuesta:
        ```json
        {
            "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
        }
        ```
    """
    access_token = fields.Str(required=True)

class ResetPasswordSchema(Schema):
    """
    Esquema para validar los datos de restablecimiento de contraseña.

    Campos:
        - `password` (str, requerido): Nueva contraseña del usuario.
        - `repeat_password` (str, requerido): Confirmación de la nueva contraseña.

    Uso:
        Este esquema se utiliza para validar los datos enviados al endpoint de restablecimiento de contraseña.

    Ejemplo de datos válidos:
        ```json
        {
            "password": "new_password123",
            "repeat_password": "new_password123"
        }
        ```
    """
    password = fields.Str(required=True)
    repeat_password = fields.Str(required=True)


class VerifyCodeSchema(Schema):
    """
    Esquema para validar los datos de recuperación de contraseña.

    Campos:
        - `email` (str, requerido): Correo electrónico del usuario que solicita la recuperación de contraseña.

    Uso:
        Este esquema se utiliza para validar los datos enviados al endpoint de recuperación de contraseña.

    Ejemplo de datos válidos:
        ```json
        {
            "email": "example@example.com"
        }
        ```
    """
    email = fields.Str(required=True)
    code = fields.Str(required=True)

class RecoveryPasswordSchema(Schema):
    """
    Esquema para validar los datos de recuperación de contraseña.

    Campos:
        - `email` (str, requerido): Correo electrónico del usuario que solicita la recuperación de contraseña.

    Uso:
        Este esquema se utiliza para validar los datos enviados al endpoint de recuperación de contraseña.

    Ejemplo de datos válidos:
        ```json
        {
            "email": "example@example.com"
        }
        ```
    """
    email = fields.Str(required=True)

class VerifyEmailSchema(Schema):
    """
    Esquema para la verificación de correo electrónico.

    Esta clase define la estructura de los datos esperados en la solicitud de verificación 
    de correo electrónico. Contiene un único campo `token`, que es obligatorio y se utiliza 
    para validar la cuenta del usuario.

    Atributos:
        token (str): Token de verificación generado y enviado al usuario.

    Uso:
        Se utiliza en el endpoint de verificación de correo electrónico para validar 
        que el usuario tiene acceso al correo registrado.

    Ejemplo de solicitud:
        ```json
        {
            "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
        }
        ```

    Validaciones:
        - `token` es obligatorio (`required=True`).

    Notas:
        - El `token` debe ser previamente generado y enviado al usuario vía correo electrónico.
        - Una vez validado el `token`, se debe actualizar el estado del usuario en la base de datos.
    """
    token = fields.Str(required=True)