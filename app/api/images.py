from flask import request
from app.utils.response import format_response
from . import api_bp
from flask.views import MethodView
from flask_jwt_extended import jwt_required
from app.schemas.images import ImageSchema
from werkzeug.datastructures import FileStorage
from app.utils.images import upload_image_to_s3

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

            # Subir imagen a AWS S3
            thumbnail_url = upload_image_to_s3(image_file, image_name)
            if not thumbnail_url:
                return format_response(500, {"image_file": ["Error uploading image, please enter a valid image."]}, "Internal Server Error")

            return format_response(201, { "image_url": thumbnail_url }, "File storaged successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error storing image: {str(e)}"]}, "Internal Server Error")