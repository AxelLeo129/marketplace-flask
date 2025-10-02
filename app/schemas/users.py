from marshmallow import Schema, fields, validate
from app.schemas.auth import ResetPasswordSchema
from app.schemas.common import (
    AuditableEntitySchema,
    PagedListRequestSchema,
    PagedListResponseSchema,
    SimpleResponseSchema,
)
from app.utils.enums import OnboardingDirection, OnboardingStep
from app.utils.json import validate_object_id

class BaseUserSchema(Schema):
    """
    Esquema base para definir los datos comunes de un usuario.

    Atributos:
        email (str): Dirección de correo electrónico del usuario (obligatoria).
        first_name (str): Primer nombre del usuario (obligatorio).
        last_name (str): Apellido del usuario (obligatorio).
        phone (str): Número de teléfono del usuario (obligatorio).
        stores (list[str]): Lista de identificadores de tiendas asociadas al usuario (opcional).
        apps (list[str]): Lista de aplicaciones accesibles para el usuario (obligatorio, mínimo un elemento).

    Validaciones:
        - `role` y `stores` deben ser ObjectId válidos.
        - `apps` debe contener al menos un elemento.

    Ejemplo:
        {
            "email": "user@example.com",
            "first_name": "John",
            "last_name": "Doe",
            "phone": "12345678",
            "stores": ["64b5f2f2d4f5a1a1a1a1a1c5"],
            "apps": ["app1"]
        }
    """
    email = fields.Email(required=True)
    first_name = fields.Str(required=True)
    last_name = fields.Str(required=True)
    phone = fields.Str(required=True)
    role = fields.Str(validate=validate_object_id)
    stores = fields.List(fields.Str(validate=validate_object_id))
    apps = fields.List(fields.Str(), require=True, validate=validate.Length(min=1))

class CreateUserSchema(BaseUserSchema, ResetPasswordSchema):
    """
    Esquema para crear un nuevo usuario.

    Hereda:
        - `BaseUserSchema`: Define los datos básicos del usuario.
        - `ResetPasswordSchema`: Incluye campos para la contraseña (`password` y `repeat_password`).

    Ejemplo:
        {
            "email": "newuser@example.com",
            "password": "password123",
            "repeat_password": "password123",
            "first_name": "Jane",
            "last_name": "Doe",
            "phone": "87654321",
            "role": "64b5f2f2d4f5a1a1a1a1a1c4",
            "stores": ["64b5f2f2d4f5a1a1a1a1a1c5"],
            "apps": ["app1"]
        }
    """
    pass

class EditUserSchema(Schema):
    """
    Esquema para editar un usuario existente.

    Atributos:
        password (str): Nueva contraseña del usuario (opcional).
        repeat_password (str): Confirmación de la nueva contraseña (opcional).
        enabled (bool): Estado de habilitación del usuario (opcional).
        phone (str): Nuevo número de teléfono del usuario (opcional).
        first_name (str): Nuevo primer nombre del usuario (opcional).
        last_name (str): Nuevo apellido del usuario (opcional).
        role (str): Identificador del rol del usuario (obligatorio).
        stores (list[str]): Lista de tiendas asociadas al usuario (opcional).
        apps (list[str]): Lista de aplicaciones accesibles (obligatorio, mínimo un elemento).

    Validaciones:
        - `role` debe ser un ObjectId válido.
        - `apps` debe contener al menos un elemento.

    Ejemplo:
        {
            "password": "newpassword123",
            "repeat_password": "newpassword123",
            "first_name": "John",
            "last_name": "Smith",
            "role": "64b5f2f2d4f5a1a1a1a1a1c4",
            "apps": ["app2"]
        }
    """
    password = fields.Str()
    repeat_password = fields.Str()
    enabled = fields.Bool()
    phone = fields.Str()
    first_name = fields.Str()
    last_name = fields.Str()
    role = fields.Str(required=True, validate=validate_object_id)
    stores = fields.List(fields.Str(validate=validate_object_id))
    apps = fields.List(fields.Str(), require=True, validate=validate.Length(min=1))

class UserSchema(AuditableEntitySchema, BaseUserSchema):
    """
    Esquema completo de un usuario con información auditable.

    Atributos adicionales:
        needs_password_reset (bool): Indica si el usuario necesita restablecer su contraseña.

    Hereda:
        - `AuditableEntitySchema`: Incluye metadatos de auditoría como `created_at`, `updated_at`.
        - `BaseUserSchema`: Define los datos básicos del usuario.

    Ejemplo:
        {
            "email": "user@example.com",
            "first_name": "John",
            "last_name": "Doe",
            "phone": "12345678",
            "role": "64b5f2f2d4f5a1a1a1a1a1c4",
            "needs_password_reset": true,
            "created_at": "2023-01-01T12:00:00Z"
        }
    """
    needs_password_reset = fields.Bool()


class ListUserSchema(PagedListResponseSchema):
    """
    Esquema para la respuesta paginada de usuarios.

    Atributos:
        items (list[UserSchema]): Lista de usuarios en la página actual.

    Hereda:
        - `PagedListResponseSchema`: Incluye metadatos de paginación como `total_items`, `total_pages`.

    Ejemplo:
        {
            "items": [
                {
                    "email": "user1@example.com",
                    ...
                },
                {
                    "email": "user2@example.com",
                    ...
                }
            ],
            "total_items": 100,
            "total_pages": 10,
            "current_page": 1,
            "per_page": 10
        }
    """
    items = fields.List(fields.Nested(UserSchema), required=True)


class ListUserRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de filtrado y paginación al listar usuarios.

    Atributos:
        search (str): Texto para buscar en los usuarios (opcional).

    Hereda:
        - `PagedListRequestSchema`: Incluye parámetros comunes de paginación.

    Ejemplo:
        {
            "page": 1,
            "per_page": 10,
            "search": "John"
        }
    """
    search = fields.Str()


class UpdatedUserResponseSchema(SimpleResponseSchema):
    """
    Esquema para la respuesta al actualizar un usuario.

    Atributos:
        updated_user (UserSchema): Datos del usuario actualizado.

    Hereda:
        - `SimpleResponseSchema`: Incluye un mensaje adicional.

    Ejemplo:
        {
            "message": "User updated successfully",
            "updated_user": {
                "email": "user@example.com",
                ...
            }
        }
    """
    updated_user = fields.Nested(UserSchema, required=True)


class OnboardingUserRequestSchema(Schema):
    """
    Esquema para definir la etapa de onboarding de un usuario.

    Atributos:
        step (OnboardingStep): La etapa actual de onboarding.

    Ejemplo:
        {
            "step": "VERIFY_CONNECTION"
        }
    """
    step = fields.Enum(OnboardingStep, required=True)


class OnboardingUserPathRequestSchema(Schema):
    """
    Esquema para definir la dirección de la etapa de onboarding.

    Atributos:
        direction (OnboardingDirection): La dirección del flujo de onboarding (e.g., `NEXT`, `PREV`).

    Ejemplo:
        {
            "direction": "NEXT"
        }
    """
    direction = fields.Enum(OnboardingDirection, required=True)

class BirthdateSchema(Schema):
    """
    Esquema de validación para una fecha de nacimiento.

    Este esquema valida que el campo `birthdate` esté presente y tenga un formato de fecha
    válido en el patrón 'YYYY-MM-DD'. Se utiliza comúnmente para entradas donde se requiere
    verificar la fecha de nacimiento del usuario o entidad.

    Atributos
    ----------
    birthdate : fields.Date
        Campo obligatorio que representa la fecha de nacimiento en formato 'YYYY-MM-DD'.

    Ejemplo de uso
    --------------
    >>> data = {"birthdate": "1990-01-01"}
    >>> result = BirthdateSchema().load(data)
    >>> result["birthdate"]
    datetime.date(1990, 1, 1)
    """
    birthdate = fields.Date(required=True, format="%Y-%m-%d")

class AddressFieldsSchema(Schema):
    """
    Esquema para validar los datos de dirección del usuario.

    Este esquema define los campos necesarios para capturar y validar
    la información de una dirección asociada a un usuario. Se utiliza
    principalmente en las operaciones de actualización de datos de dirección.

    Atributos:
        latitud (str): Latitud de la ubicación. Campo obligatorio.
        longitud (str): Longitud de la ubicación. Campo obligatorio.
        exactAddress (str): Dirección exacta. Campo obligatorio.
        references (str): Referencias adicionales para encontrar la dirección. Campo obligatorio.
        city (str): Ciudad asociada a la dirección. Campo obligatorio.
        description (str): Descripción adicional de la dirección. Campo obligatorio.

    Uso:
        Este esquema se emplea para validar los datos proporcionados
        en los endpoints que requieren capturar o actualizar información
        de dirección del usuario.

    Ejemplo de datos válidos:
        {
            "latitud": "14.634915",
            "longitud": "-90.506882",
            "exactAddress": "Av. Reforma 1-01",
            "references": "Frente al parque central",
            "city": "Ciudad de Guatemala",
            "description": "Oficina principal"
        }

    Notas:
        - Todos los campos son obligatorios.
        - La validación garantiza que los campos no estén vacíos.
        - Las coordenadas (latitud y longitud) deben ser cadenas de texto
          que representen valores numéricos en formato string.
    """
    latitud = fields.Float(required=True)
    longitud = fields.Float(required=True)
    exactAddress = fields.Str(required=True)
    references = fields.Str(required=True)
    city = fields.Str(required=True)
    description = fields.Str(required=True)

