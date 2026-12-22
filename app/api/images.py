from flask import request
from app.utils.response import format_response
from . import api_bp
from flask.views import MethodView
from flask_jwt_extended import jwt_required
from app.schemas.images import ImageSchema
from werkzeug.datastructures import FileStorage
import re
from app.utils.images import upload_image_to_s3
from app.utils.permissions import get_current_user, get_role_name

# Tipos de imagen permitidos (se valida el content-type y la extensión)
ALLOWED_IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
# Nombre seguro: letras, números y guiones + extensión (como los uuid que genera la subida)
SAFE_IMAGE_NAME = re.compile(r"^[A-Za-z0-9-]{1,64}\.(png|jpg|jpeg|webp|gif)$")


def validate_image_request(image_file):
    """
    Revisa que quien sube no sea cliente y que el archivo sea una imagen.
    Retorna una respuesta de error, o None si todo está bien.
    """
    user = get_current_user()
    if not user or get_role_name(user) == "customer":
        return format_response(403, {"error": "You are not allowed to upload images"}, "Forbidden")
    extension = image_file.filename.rsplit(".", 1)[-1].lower() if "." in image_file.filename else ""
    if image_file.content_type not in ALLOWED_IMAGE_TYPES or extension not in ALLOWED_EXTENSIONS:
        return format_response(422, {"form": {"image_file": ["Only PNG, JPG, WEBP or GIF images are allowed"]}}, "Unprocessable Entity")
    return None

@api_bp.route("/images")
class Images(MethodView):
    """
    Endpoint para la gestión de imágenes en AWS S3.

    Métodos:
        - POST: Permite subir una nueva imagen a AWS S3.
    
    Requiere autenticación con JWT y permisos de administrador del sistema o administrador de tienda.
    """
    decorators = [jwt_required()]

    @api_bp.arguments(ImageSchema, location="form")
    def post(self, image_data: ImageSchema):
        """
        Sube una imagen a AWS S3 y devuelve la URL pública.

        La imagen se obtiene desde `form-data` bajo el campo `image_file`.
        Se valida que la imagen sea proporcionada y no esté vacía.
        En caso de éxito, se devuelve la URL pública de la imagen almacenada.

        Returns:
            JSON: Mensaje de éxito con la URL de la imagen o mensaje de error en caso de fallo.
        """
        try:
            image_file = request.files.get("image_file")

            # Validar si la imagen es obligatoria y está vacía
            if not image_file or (image_file.filename == "" or isinstance(image_file, FileStorage) and image_file.stream.read() == b""):
                return format_response(422, {"form": {"image_file": ["Image file is required"]}}, "Unprocessable Entity")

            error = validate_image_request(image_file)
            if error:
                return error

            # Subir imagen a AWS S3
            thumbnail_url = upload_image_to_s3(image_file)
            if not thumbnail_url:
                return format_response(500, {"image_file": ["Error uploading image, please enter a valid image."]}, "Internal Server Error")

            return format_response(201, {"image_url": thumbnail_url}, "File storaged successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error storing image: {str(e)}"]}, "Internal Server Error")
        
@api_bp.route("/images/<string:image_name>")
class ImagesId(MethodView):
    """
    Endpoint para la actualización de imágenes en AWS S3.

    Métodos:
        - PATCH: Permite reemplazar una imagen existente en AWS S3 sin cambiar su URL.
    
    Requiere autenticación con JWT y permisos de administrador del sistema o administrador de tienda.
    """
    decorators = [jwt_required()]

    @api_bp.arguments(ImageSchema, location="form")
    def patch(self, image_data: ImageSchema, image_name: str):
        """
        Reemplaza una imagen existente en AWS S3 con una nueva, manteniendo la misma URL.

        La imagen nueva se obtiene desde `form-data` bajo el campo `image_file`.
        Se valida que la imagen sea proporcionada y no esté vacía.
        La imagen previa es sobrescrita en AWS S3 con el mismo nombre.

        Args:
            image_data (ImageSchema): Esquema de validación de la imagen.
            image_name (str): Nombre del archivo de imagen existente que será reemplazado.

        Returns:
            JSON: Mensaje de éxito con la URL de la imagen actualizada o mensaje de error en caso de fallo.
        """
        try:
            image_file = request.files.get("image_file")

            # Validar si la imagen es obligatoria y está vacía
            if not image_file or (image_file.filename == "" or isinstance(image_file, FileStorage) and image_file.stream.read() == b""):
                return format_response(422, {"form": {"image_file": ["Image file is required"]}}, "Unprocessable Entity")

            error = validate_image_request(image_file)
            if error:
                return error

            if not SAFE_IMAGE_NAME.match(image_name):
                return format_response(422, {"image_name": ["Invalid image name"]}, "Unprocessable Entity")

            # Subir imagen a AWS S3
            thumbnail_url = upload_image_to_s3(image_file, image_name)
            if not thumbnail_url:
                return format_response(500, {"image_file": ["Error uploading image, please enter a valid image."]}, "Internal Server Error")

            return format_response(201, { "image_url": thumbnail_url }, "File storaged successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error storing image: {str(e)}"]}, "Internal Server Error")