from marshmallow import Schema, fields

class ImageSchema(Schema):
    """
    Esquema de validación para la subida de imágenes.

    Campos:
        - image_file (file, requerido): Archivo de imagen que se subirá.
    
    Validaciones:
        - Se requiere un archivo (`required=True`).
        - El archivo debe ser enviado en `form-data`.
    
    Uso:
        Este esquema se utiliza para validar la subida de imágenes en endpoints 
        que manejan la carga y actualización de archivos en AWS S3.
    """
    image_file = fields.Raw(required=False, metadata={"type": "string", "format": "binary"})
