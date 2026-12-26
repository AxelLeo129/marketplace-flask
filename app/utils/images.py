import boto3
from app.config import get_config
import uuid
from pathlib import Path
from werkzeug.datastructures import FileStorage

def upload_image_to_s3(image: FileStorage, filename: str = None, folder: str = "/"):
    """
    Sube una imagen a Amazon S3 y reemplaza la anterior si ya existe.

    Args:
        image (FileStorage): Archivo de imagen recibido en la solicitud.
        existing_url (str, opcional): URL de la imagen existente para mantener el mismo nombre.
        folder (str, opcional): Carpeta en S3 donde se almacenará la imagen.

    Returns:
        str: URL pública de la imagen en S3.
    """
    if get_config().STORAGE_BACKEND == "local":
        return save_image_locally(image, filename)

    try:
        credentials = get_config()
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=credentials.AWS_ACCESS_KEY,
            aws_secret_access_key=credentials.AWS_SECRET_KEY,
            region_name=credentials.AWS_REGION,
        )

        if filename is None:
            # Si no hay imagen previa, generar un nuevo nombre
            file_extension = image.filename.split(".")[-1]
            filename = f"{uuid.uuid4()}.{file_extension}"

        s3_path = f"{folder}{filename}"

        # 📌 Resetear el stream antes de subirlo
        image.seek(0)

        # Sube la imagen a S3 (sobrescribe si ya existe)
        s3_client.upload_fileobj(
            image,
            credentials.AWS_BUCKET_NAME,
            s3_path,
            ExtraArgs={"ACL": "public-read", "ContentType": image.content_type},
        )

        # Retorna la URL pública del archivo
        return f"https://{credentials.AWS_BUCKET_NAME}.s3.{credentials.AWS_REGION}.amazonaws.com/{s3_path}"
    
    except Exception as e:
        print(f"Error uploading image: {str(e)}")
        return None


# Carpeta donde se guardan las imágenes en desarrollo (Flask la sirve en /static/uploads)
LOCAL_UPLOADS_DIR = Path(__file__).resolve().parent.parent / "static" / "uploads"


def save_image_locally(image: FileStorage, filename: str = None):
    """
    Guarda la imagen en app/static/uploads en lugar de S3 (solo para desarrollo local).

    Returns:
        str: URL pública de la imagen servida por Flask, o None si falló.
    """
    try:
        if filename is None:
            filename = f"{uuid.uuid4()}.{image.filename.rsplit('.', 1)[-1].lower()}"
        LOCAL_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        image.seek(0)
        image.save(LOCAL_UPLOADS_DIR / filename)
        return f"{get_config().API_URL}/static/uploads/{filename}"
    except Exception as e:
        print(f"Error saving image locally: {str(e)}")
        return None
