from datetime import datetime, timedelta
from bson import ObjectId
from app import mongo
from app.config import get_config
from app.schemas.auth import AccessTokenSchema, LoginSchema, RecoveryPasswordSchema, ResetPasswordSchema, VerifyCodeSchema, VerifyEmailSchema
from app.schemas.common import SimpleResponseSchema
from app.schemas.users import AddressFieldsSchema, BirthdateSchema, CreateUserSchema
from app.utils.email import send_email
from app.utils.enums import EmailType, OnboardingStep
from app.utils.token import generate_token_with_expired
from . import auth_bp
from flask import jsonify, render_template
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, jwt_required
from werkzeug.security import generate_password_hash, check_password_hash
from app.utils.datetime import as_utc, now
from pymongo.errors import PyMongoError
import secrets

MINUTES_TO_CHANGE_PASS = 10
MINUTES_TO_EXPIRE_TOKEN = 60 * 24

# Código de verificación por email (recuperar contraseña desde la app)
VERIFICATION_CODE_MINUTES = 10        # vigencia del código
VERIFICATION_MAX_ATTEMPTS = 5         # intentos fallidos antes de bloquear
VERIFICATION_LOCK_MINUTES = 15        # duración del bloqueo
VERIFICATION_RESEND_SECONDS = 60      # espera mínima entre envíos

# Campos internos que nunca deben salir en una respuesta
SENSITIVE_USER_FIELDS = (
    "password", "apps", "email_verification_token", "token_expiration",
    "verification_code", "verification_code_hash", "verification_code_expires_at",
    "verification_code_sent_at", "verification_failed_attempts", "verification_locked_until",
)

# Respuesta genérica para no revelar qué correos están registrados
GENERIC_EMAIL_SENT_MSG = "If the email is registered, you will receive a message shortly"


def create_password_reset_token(email: str) -> str:
    """Token corto que solo sirve para llamar a /auth/reset-password."""
    return create_access_token(
        identity=email,
        expires_delta=timedelta(minutes=MINUTES_TO_CHANGE_PASS),
        additional_claims={"needs_password_reset": True},
    )

@auth_bp.route("/register", methods=["POST"])
@auth_bp.arguments(CreateUserSchema)
@auth_bp.response(status_code=201, description="User created successfully")
@auth_bp.response(status_code=409, description="Username already exists")
def register(args):
    """
    Crea un nuevo usuario en la base de datos y envía un correo de verificación. (Test)

    Este endpoint permite registrar un nuevo usuario validando sus datos, generando un token de verificación de correo electrónico,
    y enviando un correo de verificación utilizando una plantilla dinámica.

    Decoradores:
        - `@auth_bp.arguments(CreateUserSchema)`: Valida que los datos del usuario cumplan con el esquema `CreateUserSchema`.
        - `@auth_bp.response(status_code=201)`: Devuelve un código 201 en caso de creación exitosa.
        - `@auth_bp.response(status_code=409)`: Devuelve un código 409 si el correo ya existe en la base de datos.

    Args:
        args (dict): Datos del usuario extraídos del esquema `CreateUserSchema`. Contiene:
            - `email` (str): Dirección de correo electrónico del usuario.
            - `password` (str): Contraseña del usuario.
            - `repeat_password` (str): Confirmación de la contraseña.
            - `first_name` (str): Nombre del usuario.
            - `last_name` (str): Apellido del usuario.
            - `phone` (str): Número de teléfono del usuario.
            - `apps` (list): Lista de aplicaciones asociadas al usuario.
            - `stores` (list): Lista de identificadores de las tiendas asociadas al usuario (opcional).

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 201: Usuario creado exitosamente.
            - 400: Error en la validación de contraseñas, IDs de rol o tiendas.
            - 409: El correo electrónico ya existe.
            - 500: Error interno al crear el usuario.

    Ejemplo de solicitud:
        POST /auth/register
        {
            "email": "user@example.com",
            "password": "password123",
            "repeat_password": "password123",
            "first_name": "John",
            "last_name": "Doe",
            "phone": "1234567890",
            "apps": ["app1", "app2"],
            "stores": ["64b5f2f2d4f5a1a1a1a1a1b2"]
        }

    Ejemplo de respuesta exitosa:
        HTTP/1.1 201 Created
        {
            "msg": "User created successfully"
        }

    Ejemplo de errores:
        HTTP/1.1 400 Bad Request
        {
            "msg": "Passwords do not match"
        }

        HTTP/1.1 409 Conflict
        {
            "msg": "User already exists"
        }

        HTTP/1.1 400 Bad Request
        {
            "msg": "Invalid role ID"
        }

        HTTP/1.1 500 Internal Server Error
        {
            "msg": "Unable to create user, try again later"
        }

    Notas:
        - Valida que las contraseñas coincidan, de lo contrario devuelve un error 400.
        - Convierte los identificadores de `role` y `stores` a `ObjectId`. Si alguno no es válido, devuelve un error 400.
        - Genera un token de verificación de correo electrónico que se incluye en el correo de confirmación.
        - Si el correo ya está registrado, devuelve un error 409.
        - Envía un correo de verificación utilizando la plantilla `EmailType.ACCOUNT_VERIFICATION`.
        - El usuario creado tiene el campo `enabled` en `False` hasta que complete el proceso de verificación de correo.
    """
    try:
        email = args.get("email")
        password = args.get("password")
        repeat_password = args.get("repeat_password")
        first_name = args.get("first_name")
        last_name = args.get("last_name")
        phone = args.get("phone")
        apps = args.get("apps")
        stores = args.get("stores", [])

        if password != repeat_password:
            return jsonify({"msg": "Passwords do not match"}), 400

        if mongo.db.users.find_one({"email": email}):
            return jsonify({"msg": "User already exists"}), 409

        hashed_password = generate_password_hash(password)

        key = get_config().CUSTOMER_KEY

        role = mongo.db.roles.find_one({"key": key })
        if not role:
            return jsonify({ "msg": "Role not found" }), 404

        converted_stores = []
        for store in stores:
            try:
                converted_stores.append(ObjectId(store))
            except Exception:
                return jsonify({"msg": f"Invalid store ID: {store}"}), 400

        token, _exp = generate_token_with_expired()

        new_user = {
            "email": email,
            "password": hashed_password,
            "role": role["_id"],
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
            "apps": apps,
            "stores": converted_stores,
            "enabled": False,
            "onboarding": {
                "step": OnboardingStep.CREATED_USER.value
            },
            "created_at": now(),
            "created_by": email,
            "email_verified": False,
            "email_verification_token": token
        }
        with mongo.db.client.start_session() as session:
            with session.start_transaction():
                result = mongo.db.users.insert_one(new_user, session=session)
                response = send_email(email, "Verificación de cuenta", { "name": f"{first_name} {last_name}".strip(), "validationLink": get_config().API_URL + '/auth/verify-email?token=' + token }, EmailType.ACCOUNT_VERIFICATION)
                if not result.inserted_id or response != 202:
                    session.abort_transaction()
                    return jsonify({"msg": "Unable to create user, try again later"}), 500
            
                session.commit_transaction()
                return jsonify({"msg": "User created successfully"}), 201
                    
    except PyMongoError as e:
        return jsonify({"msg": "Database error", "error": str(e)}), 500
    except Exception as e:
        return jsonify({"msg": "Internal server error", "error": str(e)}), 500


@auth_bp.route("/login", methods=["POST"])
@auth_bp.arguments(LoginSchema)
@auth_bp.response(401, SimpleResponseSchema, description="Bad username or password")
@auth_bp.response(403, SimpleResponseSchema, description="User does not have access to this app")
def login(args):
    """
    Maneja la autenticación de un usuario mediante su correo electrónico, contraseña y aplicación.

    Esta función realiza las siguientes validaciones:
    1. Verifica que el correo electrónico proporcionado corresponda a un usuario existente.
    2. Comprueba que el usuario tenga acceso a la aplicación especificada.
    3. Valida las credenciales (contraseña) del usuario.
    4. Genera un token de acceso (JWT) con los permisos específicos del usuario.

    Los casos de error incluyen:
    - Usuario no encontrado (401).
    - Acceso denegado a la aplicación (403).
    - Contraseña incorrecta (401).

    Si las validaciones son exitosas, devuelve un token JWT con las siguientes configuraciones:
    - Rol del usuario (claims adicionales en el token).
    - Expiración del token, dependiendo de las necesidades del usuario.

    Args:
        args (dict): Diccionario con los parámetros validados de la solicitud, que incluye:
            - email (str): Correo electrónico del usuario.
            - password (str): Contraseña del usuario.
            - app (str): Aplicación a la que el usuario desea acceder.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Inicio de sesión exitoso, devuelve el token JWT.
            - 401: Credenciales incorrectas (correo o contraseña).
            - 403: Usuario no autorizado para acceder a la aplicación.

    Ejemplo de solicitud:
        POST /login
        {
            "email": "usuario@ejemplo.com",
            "password": "contraseña_secreta",
            "app": "web"
        }

    Ejemplo de respuesta exitosa:
        HTTP/1.1 200 OK
        {
            "access_token": "<token_jwt>",
            "expires": 86400
        }

    Ejemplo de error:
        HTTP/1.1 401 Unauthorized
        {
            "message": "Bad email or password"
        }
    """
    email = args.get("email")
    password = args.get("password")
    app = args.get("app")
    user = mongo.db.users.find_one({"email": email, "_deleted": {"$ne": True}})

    # Mismo mensaje para correo inexistente o contraseña incorrecta (no revela cuentas)
    if not user or not user.get("enabled") or not check_password_hash(user["password"], password):
        return jsonify({"message": "Bad email or password"}), 401

    if app not in user.get("apps", []):
        return jsonify({"message": "User does not have access to this app"}), 403

    role = mongo.db.roles.find_one({"_id": user["role"]})
    for key in SENSITIVE_USER_FIELDS:
        user.pop(key, None)

    if user.get("needs_password_reset"):
        return jsonify(access_token=create_password_reset_token(email), user=user), 200

    access_token = create_access_token(
        expires_delta=timedelta(minutes=MINUTES_TO_EXPIRE_TOKEN),
        identity=email,
        additional_claims={"role": role["name"] if role else ""},
    )
    return jsonify(access_token=access_token, expires=MINUTES_TO_EXPIRE_TOKEN * 60, user=user), 200

@auth_bp.route("/verify-code", methods=["POST"])
@auth_bp.response(200, SimpleResponseSchema, description="Code verified successfully")
@auth_bp.response(400, SimpleResponseSchema, description="Invalid code or email")
@auth_bp.arguments(VerifyCodeSchema)
def verify_code(args):
    """
    Verifica el código de verificación de 4 dígitos enviado al correo electrónico del usuario.

    Este método busca al usuario en la base de datos mediante su correo electrónico,
    valida el código ingresado y elimina el campo `verification_code` si coincide.

    Decoradores:
        - `@auth_bp.response(200, SimpleResponseSchema)`: Código verificado exitosamente.
        - `@auth_bp.response(400, SimpleResponseSchema)`: Código o correo inválido.

    Args:
        args (dict): Contiene los argumentos validados de la solicitud, incluyendo:
            - `email` (str): Dirección de correo electrónico del usuario.
            - `code` (str): Código de verificación enviado al correo.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Código verificado exitosamente.
            - 400: Código o correo inválido.
            - 500: Error interno al procesar la solicitud.

    Ejemplo de solicitud:
        {
            "email": "example@example.com",
            "code": "1234"
        }

    Ejemplo de respuesta exitosa:
        {
            "message": "Code verified successfully"
        }

    Ejemplo de errores:
        - HTTP/1.1 400 Bad Request:
          {
              "message": "Invalid code or email"
          }

        - HTTP/1.1 500 Internal Server Error:
          {
              "message": "Unable to verify code, try again later"
          }

    Notas:
        - El código vence a los 10 minutos y se puede usar una sola vez.
        - Tras 5 intentos fallidos el código se invalida y la cuenta se bloquea 15 minutos (429).
        - El token devuelto dura 10 minutos y solo sirve para `/auth/reset-password`.
    """
    email = args.get("email")
    code = str(args.get("code", ""))
    user = mongo.db.users.find_one({"email": email, "_deleted": {"$ne": True}})
    invalid = (jsonify({"message": "Invalid code or email"}), 400)
    if not user:
        return invalid

    current = now()
    locked_until = as_utc(user.get("verification_locked_until"))
    if locked_until and locked_until > current:
        return jsonify({"message": "Too many attempts, try again later"}), 429

    code_hash = user.get("verification_code_hash")
    expires_at = as_utc(user.get("verification_code_expires_at"))
    if not code_hash or not expires_at or expires_at < current:
        return invalid

    if not check_password_hash(code_hash, code):
        attempts = user.get("verification_failed_attempts", 0) + 1
        update = {"$set": {"verification_failed_attempts": attempts}}
        if attempts >= VERIFICATION_MAX_ATTEMPTS:
            # Se invalida el código y se bloquea un tiempo para frenar la fuerza bruta
            update = {
                "$set": {
                    "verification_failed_attempts": 0,
                    "verification_locked_until": current + timedelta(minutes=VERIFICATION_LOCK_MINUTES),
                },
                "$unset": {"verification_code_hash": "", "verification_code_expires_at": ""},
            }
        mongo.db.users.update_one({"_id": user["_id"]}, update)
        return invalid

    # Código correcto: se consume (un solo uso) y se entrega un token que solo permite cambiar la contraseña
    mongo.db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {"verification_failed_attempts": 0},
            "$unset": {"verification_code_hash": "", "verification_code_expires_at": "", "verification_code": ""},
        },
    )
    return jsonify({"message": "Code verified successfully", "token": create_password_reset_token(email)}), 200

@auth_bp.route("/send-verification-code", methods=["POST"])
@auth_bp.response(200, SimpleResponseSchema, description="Verification code sent")
@auth_bp.response(401, SimpleResponseSchema, description="User not found")
@auth_bp.arguments(RecoveryPasswordSchema)
def send_verification_code(args):
    """
    Envía un código de verificación de 4 dígitos al correo electrónico del usuario.

    Este método busca al usuario en la base de datos mediante su correo electrónico,
    genera un código aleatorio de 4 dígitos y lo envía mediante el servicio SendGrid.

    Decoradores:
        - `@auth_bp.response(200, SimpleResponseSchema)`: Código enviado exitosamente.
        - `@auth_bp.response(401, SimpleResponseSchema)`: Usuario no encontrado.

    Args:
        args (dict): Contiene los argumentos validados de la solicitud, incluyendo:
            - `email` (str): Dirección de correo electrónico del usuario.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Solicitud recibida (exista o no el correo).
            - 429: Se pidió un código hace menos de 60 segundos.
            - 500: Error interno al enviar el correo.

    Ejemplo de solicitud:
        {
            "email": "example@example.com"
        }

    Ejemplo de respuesta exitosa:
        {
            "message": "Verification code sent successfully"
        }

    Ejemplo de errores:
        - HTTP/1.1 401 Unauthorized:
          {
              "message": "User not found"
          }

        - HTTP/1.1 500 Internal Server Error:
          {
              "message": "Unable to send verification code, try again later"
          }

    Notas:
        - Genera un código aleatorio de 4 dígitos con `secrets` y guarda solo su hash.
        - Responde 200 con el mismo mensaje aunque el correo no exista (no revela cuentas).
        - Se puede pedir un código nuevo cada 60 segundos (429 si es antes).
    """
    email = args.get("email")
    user = mongo.db.users.find_one({"email": email, "_deleted": {"$ne": True}})
    if not user:
        # No se revela si el correo existe
        return jsonify({"message": GENERIC_EMAIL_SENT_MSG}), 200

    current = now()
    sent_at = as_utc(user.get("verification_code_sent_at"))
    if sent_at and (current - sent_at).total_seconds() < VERIFICATION_RESEND_SECONDS:
        return jsonify({"message": "Wait a minute before requesting another code"}), 429

    # Código de 4 dígitos (la app usa un input de 4); se guarda solo su hash
    verification_code = f"{secrets.randbelow(10000):04d}"
    mongo.db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "verification_code_hash": generate_password_hash(verification_code),
                "verification_code_expires_at": current + timedelta(minutes=VERIFICATION_CODE_MINUTES),
                "verification_code_sent_at": current,
            },
            "$unset": {"verification_code": ""},
        },
    )

    response = send_email(
        user["email"],
        "Código de Verificación",
        {"name": f"{user['first_name']} {user['last_name']}".strip(), "code": verification_code},
        EmailType.VERIFICATION_CODE,
    )
    if response != 202:
        return jsonify({"message": "Unable to send verification code, try again later"}), 500
    return jsonify({"message": GENERIC_EMAIL_SENT_MSG}), 200

@auth_bp.route("/reset-password", methods=["POST"])
@jwt_required()
@auth_bp.arguments(ResetPasswordSchema)
@auth_bp.response(200, AccessTokenSchema, description="Login successful")
@auth_bp.response(401, SimpleResponseSchema, description="Bad email or password")
def reset_password(payload: ResetPasswordSchema):
    """
    Restablece la contraseña de un usuario autenticado.

    Este método permite a un usuario restablecer su contraseña en caso de que
    sea necesaria una actualización o si el sistema lo requiere, como cuando
    la cuenta está configurada para forzar un cambio de contraseña.

    Decoradores:
        - `@jwt_required()`: Requiere que el usuario esté autenticado mediante un token JWT.
        - Solo acepta tokens con el claim `needs_password_reset` (los de recuperación o contraseña temporal); 403 si no.
        - `@auth_bp.arguments(ResetPasswordSchema)`: Valida que los datos de entrada cumplan con el esquema `ResetPasswordSchema`.

    Args:
        payload (ResetPasswordSchema): Diccionario con los datos necesarios para restablecer la contraseña. Contiene:
            - `password` (str): La nueva contraseña.
            - `repeat_password` (str): Confirmación de la nueva contraseña.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Contraseña restablecida exitosamente.
            - 400: Error en la validación de datos o si el usuario no existe.
            - 500: Error interno al intentar actualizar la contraseña.

    Ejemplo de solicitud:
        POST /reset-password
        {
            "password": "newpassword123",
            "repeat_password": "newpassword123"
        }

    Ejemplo de respuesta exitosa:
        HTTP/1.1 200 OK
        {
            "message": "Password reset successful"
        }

    Ejemplo de errores:
        HTTP/1.1 400 Bad Request
        {
            "message": "Password and repeat password do not match"
        }

        HTTP/1.1 400 Bad Request
        {
            "message": "User associated does not exist"
        }

        HTTP/1.1 500 Internal Server Error
        {
            "message": "Unable to update user, try again later"
        }

    Notas:
        - Si las contraseñas no coinciden (`password` y `repeat_password`), devuelve un error 400.
        - Valida que el usuario autenticado exista y esté habilitado antes de intentar actualizar la contraseña.
        - Genera un hash seguro de la nueva contraseña utilizando `generate_password_hash`.
        - Actualiza el campo `needs_password_reset` a `False` para indicar que el cambio fue exitoso.
        - Si la actualización en la base de datos falla, devuelve un error 500.
    """
    if not get_jwt().get("needs_password_reset"):
        return jsonify({"message": "A password reset token is required"}), 403

    if payload["password"] != payload["repeat_password"]:
        return jsonify({"message": "Password and repeat password do not match"}), 400

    identity_user = get_jwt_identity()
    if not mongo.db.users.find_one(
        {"email": identity_user, "_deleted": {"$ne": True}}
    ):
        return jsonify({"message": "User associated does not exist"}), 400

    hashed_password = generate_password_hash(payload["password"])
    update_payload = {"needs_password_reset": False, "password": hashed_password}
    result = mongo.db.users.update_one(
        {"email": identity_user}, {"$set": update_payload}
    )
    if result.modified_count > 0:
        return jsonify({"message": "Password reset successful"}), 200
    else:
        return jsonify({"message": "Unable to update user, try again later"}), 500

@auth_bp.route("/recovery-password", methods=["POST"])
@auth_bp.response(200, SimpleResponseSchema, description="Recovery email sent")
@auth_bp.response(401, SimpleResponseSchema, description="User not found")
@auth_bp.arguments(RecoveryPasswordSchema)
def recovery_password(args):
    """
    Recupera la contraseña de un usuario y envía un correo electrónico con las instrucciones.

    Este método busca al usuario en la base de datos mediante su correo electrónico, genera
    una nueva contraseña aleatoria, marca al usuario como que necesita restablecer su contraseña,
    y envía un correo electrónico con los detalles de la recuperación.

    Decoradores:
        - `@auth_bp.response(200, SimpleResponseSchema)`: Indica que el correo de recuperación se envió exitosamente.
        - `@auth_bp.response(401, SimpleResponseSchema)`: Indica que el usuario no fue encontrado.
        - `@auth_bp.arguments(RecoveryPasswordSchema)`: Valida los datos proporcionados según el esquema `RecoveryPasswordSchema`.

    Args:
        args (dict): Contiene los argumentos validados de la solicitud, incluyendo:
            - `email` (str): Dirección de correo electrónico del usuario.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Correo de recuperación enviado correctamente.
            - 401: Usuario no encontrado.
            - 500: Error interno al actualizar el usuario o enviar el correo.

    Ejemplo de solicitud:
        ```json
        {
            "email": "example@example.com"
        }
        ```

    Ejemplo de respuesta exitosa:
        ```json
        {
            "message": "Email send correctly"
        }
        ```

    Ejemplo de errores:
        - HTTP/1.1 401 Unauthorized:
          ```json
          {
              "message": "User not found"
          }
          ```

        - HTTP/1.1 500 Internal Server Error:
          ```json
          {
              "message": "Unable to update user, try again later"
          }
          ```

    Notas:
        - NO cambia la contraseña: la actual sigue funcionando hasta que el dueño use el enlace.
        - El enlace lleva un token de 10 minutos que solo sirve para `/auth/reset-password`.
        - Responde 200 con el mismo mensaje aunque el correo no exista (no revela cuentas).

    """
    email = args.get("email")
    user = mongo.db.users.find_one({"email": email, "_deleted": {"$ne": True}})
    if not user:
        # No se revela si el correo existe
        return jsonify({"message": GENERIC_EMAIL_SENT_MSG}), 200

    # La contraseña actual sigue funcionando hasta que el dueño use el enlace
    reset_password_url = get_config().RESET_PASSWORD_URL + f"?access_token={create_password_reset_token(email)}"
    response = send_email(
        user["email"],
        "Recuperación de contraseña",
        {"name": f"{user['first_name']} {user['last_name']}".strip(), "resetPasswordUrl": reset_password_url},
        EmailType.RECOVERY_PASSWORD,
    )
    if response != 202:
        return jsonify({"message": "Unable to send email, try again later"}), 500
    return jsonify({"message": GENERIC_EMAIL_SENT_MSG}), 200

@auth_bp.route("/verify-email", methods=["GET"])
@auth_bp.arguments(VerifyEmailSchema, location="query")
def verify_email(args):
    """
    Verifica el correo electrónico de un usuario utilizando un token enviado por la URL.

    Este endpoint busca un usuario cuyo `email_verification_token` coincida con el token
    proporcionado en los parámetros de la consulta (`query`). Si se encuentra y el proceso
    de verificación es exitoso, se actualiza el estado del usuario para marcar el correo como verificado.

    Parámetros
    ----------
    args : dict
        Diccionario con los argumentos de la solicitud. Debe incluir:
        - token (str): Token de verificación único enviado al correo del usuario.

    Retorna
    -------
    Response
        Plantilla HTML que muestra el resultado de la verificación:
        - Si el token es válido y el usuario se actualiza correctamente, se muestra una plantilla de éxito.
        - Si el token no es válido o ocurre un error, se muestra una plantilla de error.

    Códigos de estado HTTP esperados
    --------------------------------
    - 200 OK: Verificación exitosa del correo electrónico.
    - 400 Bad Request: Token inválido o no encontrado.
    - 500 Internal Server Error: Error inesperado o fallo en la base de datos.

    Ejemplo
    -------
    Solicitud:
        GET /auth/verify-email?token=abc123

    Posible respuesta (éxito):
        HTTP/1.1 200 OK
        Renderiza 'verified-template.html'

    Posible respuesta (error):
        HTTP/1.1 400 Bad Request
        Renderiza 'error.html' con mensaje explicativo.
    """
    try:
        token = args.get("token")
        user = mongo.db.users.find_one({"email_verification_token": token})
        if not user:
            return render_template("error.html", msg="Token inválido")
        user["enabled"] = True
        user["email_verification_token"] = None
        user["email_verified"] = True
        with mongo.cx.start_session() as session:
            with session.start_transaction():
                result = mongo.db.users.update_one({"_id": user["_id"]}, {"$set": user}, session=session)
                if result.modified_count > 0:
                    return render_template("verified-template.html")
                else:
                    return render_template("error.html", msg="No se pudo actualizar el usuario. Intente nuevamente más tarde")
    except PyMongoError as e:
        return render_template("error.html", msg="Error en la base de datos.")
    except Exception as e:
        return render_template("error.html", msg="Error en el servidor, intente más tarde.")
    
@auth_bp.route("/resend-verification-email", methods=["POST"])
@auth_bp.arguments(RecoveryPasswordSchema)
def resend_verification_email(args):
    """
    Reenvía el correo de verificación de cuenta a un usuario.

    Este endpoint genera un nuevo token de verificación y lo envía al correo
    electrónico asociado al usuario.

    Args:
        args (dict): Argumentos de la solicitud que contienen:
            - `email` (str): Dirección de correo electrónico del usuario.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 201: Correo de verificación reenviado exitosamente.
            - 404: Usuario no encontrado.
            - 400: El correo ya fue verificado.

    Ejemplo de solicitud:
        POST /auth/resend-verification-email
        {
            "email": "user@example.com"
        }

    Ejemplo de respuesta exitosa:
        HTTP/1.1 201 Created
        {
            "msg": "Verification email resent"
        }

    Ejemplo de error:
        HTTP/1.1 404 Not Found
        {
            "message": "User not found"
        }
    """
    email = args.get("email")
    user = mongo.db.users.find_one({"email": email})

    if not user:
        return jsonify({"message": "User not found"}), 404

    if user.get("email_verified"):
        return jsonify({"message": "Email is already verified"}), 400

    try:
        token, expiration = generate_token_with_expired()
        validation_url = get_config().API_URL + f"/auth/verify-email?token={token}"
        email_name = f"{user['first_name']} {user['last_name']}".strip()
        
        with mongo.cx.start_session() as session:
            with session.start_transaction():
                result = mongo.db.users.update_one(
                    {
                        "_id": user["_id"]
                    }, 
                    {
                        "$set": {
                            "email_verification_token": token, 
                            "token_expiration": expiration
                        }
                    },
                    session=session
                )
                response = send_email(email, "Verificación de email", {"name": email_name, "validationLink": validation_url}, EmailType.ACCOUNT_VERIFICATION)
                if result.modified_count > 0 and response == 202:
                    return jsonify({"msg": "Verification email resent"}), 201
                else:
                    return jsonify({"msg": "Unable to create user, try again later"}), 500
    except PyMongoError as e:
            return jsonify({"message": "Database transaction error", "details": str(e)}), 500
    except Exception as ex:
        return jsonify({"message": "An unexpected error occurred", "details": str(ex)}), 500

@auth_bp.route("/address-information/<string:address_id>", methods=["PUT"])
@auth_bp.arguments(AddressFieldsSchema)
@jwt_required()
def update_address_information(args, address_id):
    """
    Actualiza la información de dirección de un usuario.

    Este endpoint permite actualizar la dirección asociada al usuario autenticado, 
    incluyendo coordenadas, dirección exacta, referencias y descripción.

    Args:
        args (dict): Argumentos de la solicitud que contienen:
            - `latitud` (str): Latitud de la ubicación.
            - `longitud` (str): Longitud de la ubicación.
            - `exactAddress` (str): Dirección exacta.
            - `references` (str): Referencias para encontrar la dirección.
            - `city` (str): Ciudad asociada.
            - `description` (str): Descripción adicional de la dirección.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Dirección actualizada exitosamente.
            - 400: Usuario no encontrado o dirección no encontrada.
            - 500: Error interno al actualizar la información.
    """
    try:
        identity_user = get_jwt_identity()
        user = mongo.db.users.find_one({"email": identity_user, "_deleted": {"$ne": True}})
        if not user:
            return jsonify({"message": "User associated does not exist"}), 400

        # Obtener la lista de direcciones del usuario
        addresses = user.get("addresses", [])

        # Buscar la dirección por ID
        address_found = next((a for a in addresses if str(a["_id"]) == address_id), None)
        if not address_found:
            return jsonify({"message": "Address not found"}), 404

        # Actualizar los campos de la dirección encontrada
        address_found.update({
            "latitud": args.get("latitud", address_found.get("latitud")),
            "longitud": args.get("longitud", address_found.get("longitud")),
            "exactAddress": args.get("exactAddress", address_found.get("exactAddress")),
            "references": args.get("references", address_found.get("references")),
            "city": args.get("city", address_found.get("city")),
            "description": args.get("description", address_found.get("description")),
        })

        # Actualizar la dirección en la lista de direcciones
        for i, addr in enumerate(addresses):
            if str(addr["_id"]) == address_id:
                addresses[i] = address_found
                break

        # Actualizar el usuario en la base de datos
        mongo.db.users.update_one({"_id": user["_id"]}, {"$set": {"addresses": addresses}})
        
        return jsonify({"message": "Address information updated"}), 200
    except Exception as e:
        return jsonify({"message": "Unable to update user, try again later", "details": str(e)}), 500


@auth_bp.route("/address-information", methods=["POST"])
@auth_bp.arguments(AddressFieldsSchema)
@jwt_required()
def address_information(args):
    """
    Actualiza la información de dirección de un usuario.

    Este endpoint permite actualizar la dirección asociada al usuario autenticado, 
    incluyendo coordenadas, dirección exacta, referencias y descripción.

    Args:
        args (dict): Argumentos de la solicitud que contienen:
            - `latitud` (str): Latitud de la ubicación.
            - `longitud` (str): Longitud de la ubicación.
            - `exactAddress` (str): Dirección exacta.
            - `references` (str): Referencias para encontrar la dirección.
            - `city` (str): Ciudad asociada.
            - `description` (str): Descripción adicional de la dirección.

    Returns:
        Response: Respuesta HTTP con uno de los siguientes códigos de estado:
            - 200: Dirección actualizada exitosamente.
            - 400: Usuario no encontrado.
            - 500: Error interno al actualizar la información.

    Ejemplo de solicitud:
        POST /auth/address-information
        {
            "latitud": 14.634915,
            "longitud": -90.506882,
            "exactAddress": "Av. Reforma 1-01",
            "references": "Frente al parque central",
            "city": "Ciudad de Guatemala",
            "description": "Oficina principal"
        }

    Ejemplo de respuesta exitosa:
        HTTP/1.1 200 OK
        {
            "message": "Address information updated"
        }

    Ejemplo de error:
        HTTP/1.1 400 Bad Request
        {
            "message": "User associated does not exist"
        }
    """
    try:
        identity_user = get_jwt_identity()
        user = mongo.db.users.find_one({"email": identity_user, "_deleted": {"$ne": True}})
        if not user:
            return jsonify({"message": "User associated does not exist"}), 400
        lat = args.get("latitud")
        long = args.get("longitud")
        exactAddress = args.get("exactAddress")
        references = args.get("references")
        city = args.get("city")
        description = args.get("description")

        address = {
            "latitud": lat,
            "longitud": long,
            "exactAddress": exactAddress,
            "references": references,
            "city": city,
            "description": description,
            "_id": ObjectId()
        }

        addresses = user.get("addresses", [])

        addresses.append(address)

        mongo.db.users.update_one({"email": identity_user}, {"$set": {"addresses": addresses}})
        
        return jsonify({"message": "Address information updated"}), 200
    except Exception as e:
        return jsonify({"message": "Unable to update user, try again later", "details": str(e)}), 500

@auth_bp.route("/birthdate", methods=["POST"])
@auth_bp.arguments(BirthdateSchema)
@jwt_required()
def update_birthdate(args):
    """
    Actualiza la fecha de nacimiento del usuario autenticado.

    Request Body:
        {
            "birthdate": "2000-01-01"
        }

    Returns:
        200 OK si se actualiza correctamente.
        400 si no se encuentra el usuario.
        500 si hay un error interno.
    """
    try:
        identity_user = get_jwt_identity()
        user = mongo.db.users.find_one({"email": identity_user, "_deleted": {"$ne": True}})

        if not user:
            return jsonify({"message": "User associated does not exist"}), 400

        birthdate = args["birthdate"]
        birthdate_dt = datetime.combine(birthdate, datetime.min.time())

        mongo.db.users.update_one(
            {"email": identity_user},
            {"$set": {"birthdate": birthdate_dt}}
        )

        return jsonify({"message": "Birthdate updated successfully"}), 200

    except Exception as e:
        return jsonify({
            "message": "Unable to update birthdate",
            "details": str(e)
        }), 500