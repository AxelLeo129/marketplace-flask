import re
from app.config import get_config
from app.schemas.users import (
    CreateUserSchema,
    EditUserSchema,
    ListUserRequestSchema,
    OnboardingUserPathRequestSchema,
    OnboardingUserRequestSchema
)
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.email import send_email
from app.utils.enums import EmailType, OnboardingDirection, OnboardingStep, SortOrder
from app.utils.response import format_response
from app.utils.token import generate_token_with_expired
from . import api_bp
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from flask_smorest import Blueprint
from app import mongo
from bson import ObjectId
from werkzeug.security import generate_password_hash
from pymongo.errors import PyMongoError
from app.utils.permissions import get_current_user, is_dev_admin

# Campos internos del usuario que nunca se devuelven en la API
PRIVATE_USER_FIELDS = (
    "password", "email_verification_token", "token_expiration", "verification_code",
    "verification_code_hash", "verification_code_expires_at", "verification_code_sent_at",
    "verification_failed_attempts", "verification_locked_until",
)

users_bp = Blueprint("users", "users", url_prefix="/users", description="Users operations")

class UsersCommons(MethodView):
    """
    Clase base para las operaciones relacionadas con usuarios.

    Proporciona métodos comunes que pueden ser utilizados por otras clases
    derivadas, como la validación de permisos y la búsqueda de usuarios
    mediante filtros.

    Decoradores:
        - `role_required`: Requiere que el usuario autenticado tenga el rol de `STORE_ADMIN` o `SYSTEM_ADMIN`.
        - `jwt_required`: Requiere que el usuario esté autenticado mediante un token JWT.

    Métodos:
        - `handle_get_user_by_filter`: Permite filtrar usuarios con criterios específicos, excluyendo campos sensibles.
    """
    decorators = [jwt_required()]

    def handle_get_user_by_filter(self, filter: dict):
        """
        Filtra usuarios en la base de datos basado en los criterios proporcionados.

        Args:
            filter (dict): Diccionario con los criterios de filtrado.

        Returns:
            Response: Respuesta HTTP con los datos del usuario filtrado o un mensaje de error:
                - 200: Usuario encontrado, devuelve los datos del usuario.
                - 404: Usuario no encontrado, devuelve un mensaje de error.

        Ejemplo de solicitud:
            filter = {"email": "user@example.com"}

        Ejemplo de respuesta exitosa:
            {
                "email": "user@example.com",
                "first_name": "John",
                "last_name": "Doe"
            }
        """
        complete_args = {**filter, "_deleted": {"$ne": True}}, {field: 0 for field in PRIVATE_USER_FIELDS}
        user = mongo.db.users.find_one(*complete_args)
        if not user:
            return format_response(404, {"not-found": "User not found"}, "Entity not found")
        role = mongo.db.roles.find_one({"_id": user["role"]})
        user["role"] = role
        if "onboarding" in user:
            user["onboarding"]["step"] = OnboardingStep(user["onboarding"]["step"]).name
        return format_response(200, oid_to_string(user), "User retrieved successfully")

@users_bp.route("")
class Users(UsersCommons):
    """
    Controlador para gestionar operaciones CRUD relacionadas con usuarios.

    Hereda de `UsersCommons` para aprovechar métodos comunes y añadir
    funcionalidades específicas como paginación y creación de usuarios.

    Métodos:
        - `get`: Lista usuarios con soporte de paginación y búsqueda.
        - `post`: Crea un nuevo usuario en el sistema.
    """
    @validate_access("/users", "read")
    @api_bp.arguments(ListUserRequestSchema, location="query")
    def get(self, pagination_options: ListUserRequestSchema):
        """
        Lista usuarios con soporte de paginación, ordenamiento y búsqueda.

        Args:
            pagination_options (ListUserRequestSchema): Esquema con los parámetros de paginación y búsqueda.

        Returns:
            Response: Respuesta HTTP con la lista de usuarios o un mensaje de error:
                - 200: Devuelve la lista paginada de usuarios.
                - 400: Solicitud inválida.

        Ejemplo de solicitud:
            GET /users?page=1&per_page=10&search=John

        Ejemplo de respuesta exitosa:
            {
                "items": [...],
                "total_items": 50,
                "total_pages": 5,
                "current_page": 1,
                "per_page": 10
            }
        """
        # Default values for pagination
        page = int(pagination_options.get("page", 1))
        per_page = int(pagination_options.get("per_page", 10))
        sort_by = pagination_options.get("sort_by")
        sort_order: SortOrder = pagination_options.get("sort_order", SortOrder.ASC)
        search: str = pagination_options.get("search")

        # Calculate the number of documents to skip
        skip = (page - 1) * per_page
        data_step = list()
        if sort_by:
            data_step.append({"$sort": {sort_by: sort_order.value}})
        data_step.append({"$skip": skip})
        data_step.append({"$limit": per_page})
        filter = dict()
        if search:
            regex_search = {"$regex": re.escape(search), "$options": "i"}
            filter["$or"] = [
                {"first_name": regex_search},
                {"last_name": regex_search},
                {"email": regex_search},
                {"phone": regex_search},
            ]
        match = {
            "$match": {**filter, "role": {"$exists": True}, "_deleted": {"$ne": True}}
        }
        # Aggregation pipeline
        pipeline = [
            match,
            {"$facet": {"totalData": data_step, "totalCount": [{"$count": "count"}]}},
            {"$project": {"totalData.pipeline_data": 0, **{f"totalData.{field}": 0 for field in PRIVATE_USER_FIELDS}}},
        ]

        # Execute the aggregation pipeline
        results = list(mongo.db.users.aggregate(pipeline))

        # Extract data from results
        users = oid_to_string(results[0]["totalData"]) if results else []
        total_count = (
            results[0]["totalCount"][0]["count"]
            if results and results[0]["totalCount"]
            else 0
        )
        total_pages = (total_count + per_page - 1) // per_page

        # Prepare the response
        return format_response(200, {
            "items": users,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Users retrieved successfully")

    @validate_access("/users", "create")
    @api_bp.arguments(CreateUserSchema)
    def post(self, user: CreateUserSchema):
        """
        Crea un nuevo usuarios de sistema o administradores de tiendas.

        Este método utiliza transacciones de MongoDB para asegurar que todos los
        cambios realizados en la base de datos se realicen de forma atómica.

        Decoradores:
            - `@api_bp.arguments(CreateUserSchema)`: Valida los datos proporcionados.
            - `@api_bp.response(201, EntityCreatedResponseSchema)`: Respuesta para creación exitosa.
            - `@api_bp.response(500, SimpleResponseSchema)`: Respuesta para errores internos.

        Args:
            user (CreateUserSchema): Diccionario con los datos del usuario a crear.

        Returns:
            Response: Respuesta HTTP con uno de los siguientes códigos de estado:
                - 201: Usuario creado exitosamente.
                - 400: Error de validación.
                - 500: Error interno al crear el usuario.
        """
        # Gestionar usuarios (incluido asignar roles) es exclusivo de dev-admin
        current_user = get_current_user()
        if not current_user or not is_dev_admin(current_user):
            return format_response(403, {"error": "Only dev-admin can manage users"}, "Forbidden")

        # Validar contraseñas
        if user["password"] != user["repeat_password"]:
            return format_response(422, {"form": "Password and repeat password do not match"}, "Unprocessable Entity")

        # Validar email duplicado
        if mongo.db.users.find_one({"email": user["email"]}):
            return format_response(409, {"exist": "Email already exists"}, "Conflict")

        # Preparar datos del usuario
        try:
            hashed_password = generate_password_hash(user["password"])
            user["password"] = hashed_password
            del user["repeat_password"]  # Eliminar el campo repeat_password
            
            user["role"] = ObjectId(user["role"])
            user["created_at"] = now()
            user["created_by"] = get_jwt_identity()
            user["needs_password_reset"] = True
            user["enabled"] = False

            # Convertir las tiendas a ObjectId
            user["stores"] = [
                ObjectId(store) for store in user.get("stores", []) if ObjectId.is_valid(store)
            ]

            # Generar token de verificación
            token, expiration = generate_token_with_expired()
            validation_url = get_config().API_URL + f"/auth/verify-email?token={token}"
            email_name = f"{user['first_name']} {user['last_name']}".strip()

            # Iniciar una sesión para manejar la transacción
            with mongo.cx.start_session() as session:
                with session.start_transaction():
                    # Insertar usuario
                    result = mongo.db.users.insert_one(
                        {
                            **user,
                            "email_verification_token": token,
                            "token_expiration": expiration,
                        },
                        session=session,
                    )

                    # Enviar correo de verificación
                    response = send_email(
                        user["email"],
                        "Verificación de email",
                        {"name": email_name, "validationLink": validation_url},
                        EmailType.ACCOUNT_VERIFICATION,
                    )

                    if not result.inserted_id or response != 202:
                        session.abort_transaction()
                        return format_response(500, {"database": "Unable to create user, try again later"}, "Internal Server Error")
                
                    session.commit_transaction()
                    return format_response(201, {"entity_id": str(result.inserted_id)}, "User created successfully")

        except PyMongoError as e:
            return format_response(500, {"database": "Database transaction error", "details": str(e)}, "Internal Server Error")
        except Exception as ex:
            return format_response(500, {"general": [f"Error creating user: {str(ex)}"]}, "Internal Server Error")

@users_bp.route("/onboarding/<string:direction>")
class UserOnboarding(MethodView):
    """
    Clase para manejar el flujo de onboarding de los usuarios.

    Esta clase implementa endpoints para avanzar o retroceder en el proceso de onboarding
    de un usuario. Se usa transacciones para asegurar la integridad de los datos.

    Decoradores:
        - `role_required(Role.CLIENT.value)`: Restringe el acceso solo a usuarios con el rol de cliente.
        - `jwt_required()`: Requiere un token JWT válido para autenticar la solicitud.

    Métodos:
        - handle_next: Maneja el avance al siguiente paso del onboarding.
        - handle_prev: Maneja el rollback al paso anterior.
        - patch: Endpoint para actualizar el estado del onboarding de un usuario.

    Respuestas:
        - 404: Usuario no encontrado.
        - 400: Paso inválido o error en el proceso.
        - 204: Estado del onboarding actualizado correctamente.
    """
    decorators = [jwt_required()]

    def handle_next(self, user, requested_step: OnboardingStep) -> dict:
        """
        Maneja el avance al siguiente paso del onboarding.

        Args:
            user (dict): Datos del usuario en la base de datos.
            requested_step (OnboardingStep): El paso al que se desea avanzar.

        Returns:
            dict: Payload con los datos actualizados para la base de datos.

        Raises:
            Exception: Si el usuario no cumple los requisitos para avanzar al siguiente paso.
        """
        update_payload = {"$set": {}}

        match requested_step:
            case OnboardingStep.EMAIL_VERIFIED:
                if not user.get("email_verified") or not user.get("enabled"):
                    raise Exception(f"User not ready to move from step {OnboardingStep.EMAIL_VERIFIED.name}")
                update_payload["$set"]["onboarding.step"] = OnboardingStep.EMAIL_VERIFIED.value

            case OnboardingStep.BIRTH_DATE:
                if not user.get("birthdate"):
                    raise Exception(f"User not ready to move from step {OnboardingStep.BIRTH_DATE.name}")
                update_payload["$set"]["onboarding.step"] = OnboardingStep.BIRTH_DATE.value

            case OnboardingStep.CONFIRM_AND_FINALIZE:
                if not user.get("addresses"):
                    raise Exception(f"User not ready to move from step {OnboardingStep.CONFIRM_AND_FINALIZE.name}")
                update_payload["$set"]["onboarding.step"] = {
                    "step": OnboardingStep.CONFIRM_AND_FINALIZE.value, 
                    "done": True 
                }

            case _:
                raise Exception(f"Invalid step {requested_step.name}")

        return update_payload

    def handle_prev(self, user, requested_step: OnboardingStep) -> dict:
        """
        Maneja el rollback al paso anterior del onboarding.

        Args:
            user (dict): Datos del usuario en la base de datos.
            requested_step (OnboardingStep): El paso desde el que se desea retroceder.

        Returns:
            dict: Payload con los datos restaurados.

        Raises:
            Exception: Si el paso solicitado no es válido para retroceder.
        """
        update_payload = {"$set": {}}

        match requested_step:
            case OnboardingStep.EMAIL_VERIFIED:
                update_payload["$set"]["onboarding.step"] = OnboardingStep.CREATED_USER.value
                update_payload["$unset"] = {"pipeline_data": ""}

            case OnboardingStep.BIRTH_DATE:
                update_payload["$set"]["onboarding.step"] = OnboardingStep.EMAIL_VERIFIED.value
                update_payload["$unset"] = {"onboarding.done": ""}

            case OnboardingStep.CONFIRM_AND_FINALIZE:
                update_payload["$set"]["onboarding.step"] = OnboardingStep.BIRTH_DATE.value
                update_payload["$unset"] = {"onboarding.done": ""}

            case _:
                raise Exception(f"Invalid step {requested_step.name} for rollback")

        return update_payload

    @validate_access("/users", "update")
    @api_bp.arguments(OnboardingUserPathRequestSchema, location="path")
    @api_bp.arguments(OnboardingUserRequestSchema, location="json")
    def patch(self, path_request: OnboardingUserPathRequestSchema, payload_request: OnboardingUserRequestSchema, **kwargs):
        """
        Endpoint para actualizar el estado del onboarding del usuario.

        Args:
            path_request (OnboardingUserPathRequestSchema): Dirección del flujo (`NEXT` o `PREV`).
            payload_request (OnboardingUserRequestSchema): Paso actual del onboarding.

        Returns:
            Response: Respuesta HTTP.

        Respuestas:
            - 404: Usuario no encontrado.
            - 400: Paso inválido o error en el proceso.
            - 204: Estado del onboarding actualizado correctamente.
        """
        username = get_jwt_identity()
        user = mongo.db.users.find_one({"email": username, "_deleted": {"$ne": True}})

        if not user:
            return format_response(404, {"not-found": "User not found"}, "Entity not found")

        requested_step = payload_request["step"]
        requested_direction = path_request["direction"]

        if "onboarding" not in user:
            return format_response(400, {"form": "Onboarding information missing"}, "Bad Request")

        current_step = user["onboarding"].get("step")

        # Validación para asegurar que solo se avance o retroceda un paso a la vez
        if abs(requested_step.value - current_step) != 1:
            return format_response(400, {"form": "Invalid step transition", "details": f"Invalid step transition: User on step {OnboardingStep(current_step).name} "f"cannot jump to {requested_step.name}"}, "Bad Request")

        if user["onboarding"].get("done"):
            return format_response(400, {"form": "User has already been onboarded"}, "Bad Request") 

        try:
            update_payload = {}
            with mongo.cx.start_session() as session:
                with session.start_transaction():
                    if requested_direction == OnboardingDirection.NEXT:
                        update_payload = self.handle_next(user, requested_step)
                    elif requested_direction == OnboardingDirection.PREV:
                        update_payload = self.handle_prev(user, requested_step)

                    if not update_payload:
                        raise Exception("Invalid step")

                    mongo.db.users.update_one({"_id": user["_id"]}, update_payload, session=session)
                    session.commit_transaction()
                    return format_response(200, {"updated": "Onboarding step updated"}, "Success")    

        except Exception as ex:
            return format_response(400, {"form": "Invalid step", "details": str(ex)}, "Bad Request")

@users_bp.route("/<string:user_id>")
class User(UsersCommons):
    """
    Controlador para operaciones CRUD de usuarios específicos.

    Esta clase proporciona métodos para recuperar, actualizar y eliminar usuarios
    basados en su identificador único (`user_id`).

    Hereda:
        UsersCommons: Proporciona métodos y lógica compartida para manejar operaciones comunes relacionadas con usuarios.

    Métodos:
        - `get`: Recupera un usuario por su ID.
        - `patch`: Actualiza los datos de un usuario específico.
        - `delete`: Elimina un usuario de forma lógica.

    Rutas:
        - GET `/users/<user_id>`: Recupera la información de un usuario.
        - PATCH `/users/<user_id>`: Actualiza los datos de un usuario.
        - DELETE `/users/<user_id>`: Elimina un usuario.

    Notas:
        - La eliminación es lógica, marcando al usuario como eliminado (`_deleted: True`).
        - Valida que el usuario exista antes de realizar operaciones de actualización o eliminación.
    """
    @validate_access("/users", "read")
    def get(self, user_id: str):
        """
        Recupera los datos de un usuario específico.

        Args:
            user_id (str): Identificador único del usuario en la base de datos.

        Returns:
            Response: Objeto JSON con los datos del usuario y código de estado HTTP 200.
            
        Ejemplo de respuesta:
            HTTP/1.1 200 OK
            {
                "email": "example@example.com",
                "first_name": "John",
                "last_name": "Doe",
                ...
            }
        """
        return self.handle_get_user_by_filter({"_id": ObjectId(user_id)})

    @validate_access("/users", "update")
    @api_bp.arguments(EditUserSchema)
    def patch(self, user: EditUserSchema, user_id: str):
        """
        Actualiza los datos de un usuario específico.

        Args:
            user (EditUserSchema): Diccionario con los datos del usuario a actualizar.
            user_id (str): Identificador único del usuario en la base de datos.

        Returns:
            Response: Respuesta HTTP indicando el resultado de la operación.
            - 200: Usuario actualizado exitosamente.
            - 400: Error en los datos proporcionados.
            - 404: Usuario no encontrado.

        Ejemplo de solicitud:
            PATCH /users/<user_id>
            {
                "first_name": "Jane",
                "last_name": "Smith",
                "password": "newpassword123",
                "repeat_password": "newpassword123"
            }

        Ejemplo de respuesta exitosa:
            HTTP/1.1 200 OK
            {
                "message": "User updated successfully",
                "updated_user": {
                    "email": "example@example.com",
                    "first_name": "Jane",
                    ...
                }
            }

        Notas:
            - Verifica que el usuario exista antes de intentar actualizar.
            - Si se proporciona una nueva contraseña, valida que coincida con `repeat_password` y la encripta antes de guardar.
            - Actualiza los metadatos (`updated_at` y `updated_by`) automáticamente.
        """
        # Gestionar usuarios (incluido asignar roles) es exclusivo de dev-admin
        current_user = get_current_user()
        if not current_user or not is_dev_admin(current_user):
            return format_response(403, {"error": "Only dev-admin can manage users"}, "Forbidden")

        if not mongo.db.users.find_one({"_id": ObjectId(user_id), "_deleted": {"$ne": True}}):
            return format_response(404, {"not-found": "User not found"}, "Entity not found")

        if "password" in user and user["password"]:
            if user["password"] != user["repeat_password"]:
                return format_response(400, {"form": "Password and repeat password do not match"}, "Bad Request")
            else:
                hashed_password = generate_password_hash(user["password"])
                user["password"] = hashed_password
                user["needs_password_reset"] = True
                del user["repeat_password"]

        user["role"] = ObjectId(user["role"])
        user["updated_at"] = now()
        user["updated_by"] = get_jwt_identity()
        mongo.db.users.update_one({"_id": ObjectId(user_id)}, {"$set": user})
        updated_user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
        updated_user = oid_to_string(updated_user)
        
        return format_response(200, { "entity_id": user_id }, "User updated successfully")

    @validate_access("/users", "delete")
    def delete(self, user_id: str):
        """
        Elimina lógicamente un usuario de la base de datos.

        Args:
            user_id (str): Identificador único del usuario en la base de datos.

        Returns:
            Response: Respuesta HTTP indicando el resultado de la operación.
            - 200: Usuario eliminado exitosamente.
            - 404: Usuario no encontrado.

        Ejemplo de solicitud:
            DELETE /users/<user_id>

        Ejemplo de respuesta exitosa:
            HTTP/1.1 200 OK
            {
                "message": "User deleted successfully",
                "entity_id": "<user_id>"
            }

        Notas:
            - Marca al usuario como eliminado (`_deleted: True`) en lugar de eliminarlo físicamente.
            - Actualiza los metadatos de eliminación (`_deleted_at`, `_deleted_by`).
        """
        # Gestionar usuarios (incluido asignar roles) es exclusivo de dev-admin
        current_user = get_current_user()
        if not current_user or not is_dev_admin(current_user):
            return format_response(403, {"error": "Only dev-admin can manage users"}, "Forbidden")

        if not mongo.db.users.find_one({"_id": ObjectId(user_id), "_deleted": {"$ne": True}}):
            return format_response(404, {"not-found": "User not found"}, "Entity not found")
        
        payload = {"_deleted": True}
        payload["_deleted_at"] = now()
        payload["_deleted_by"] = get_jwt_identity()
        payload["enabled"] = False
        mongo.db.users.update_one({"_id": ObjectId(user_id)}, {"$set": payload})
        
        return format_response(200, {"entity_id": user_id}, "User deleted successfully")

@users_bp.route("/my-profile")
class MyUserProfile(UsersCommons):
    decorators = [jwt_required()]

    @validate_access("/profile", "read")
    def get(self):
        user_identity = get_jwt_identity()
        return self.handle_get_user_by_filter({"email": user_identity})

api_bp.register_blueprint(users_bp)
