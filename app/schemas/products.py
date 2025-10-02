from marshmallow import Schema, fields
from app.schemas.common import PagedListRequestSchema

class OptionSchema(Schema):
    """
    Esquema para las opciones dentro de un acompañante de producto.

    Campos:
        - name (str): Nombre de la opción.
        - price (float): Precio adicional de la opción.
    """
    name = fields.Str(required=True)
    price = fields.Decimal(places=2, required=True)

class SideSchema(Schema):
    """
    Esquema para los acompañantes de un producto.

    Campos:
        - name (str): Nombre del acompañante.
        - description (str, opcional): Descripción del acompañante.
        - required (bool): Indica si el acompañante es obligatorio.
        - limit (int): Número máximo de opciones seleccionables.
        - options (list): Lista de opciones disponibles para el acompañante.
    """
    name = fields.Str(required=True)
    description = fields.Str()
    required = fields.Bool(required=True)
    limit = fields.Int(required=True)
    options = fields.List(fields.Nested(OptionSchema), required=True)

class ProductSchema(Schema):
    """
    Esquema base para la creación y validación de datos de un producto.

    Campos:
        - name (str): Nombre del producto.
        - description (str): Descripción del producto.
        - price (decimal): Precio del producto.
        - has_offer (bool): Indica si el producto tiene una oferta.
        - thumbnail (str): Archivo de imagen (formato base64 o binario).
    """
    name = fields.Str(required=True)
    description = fields.Str(required=False)
    price = fields.Decimal(places=2, required=True)
    thumbnail = fields.Str(required=True)
    has_offer = fields.Bool(required=False)

class EditProductSchema(Schema):
    """
    Esquema para la actualización de datos de un producto.

    Campos:
        - name (str, opcional): Nombre actualizado del producto.
        - description (str, opcional): Descripción actualizada del producto.
        - price (decimal, opcional): Precio actualizado.
        - has_offer (bool, opcional): Indica si el producto tiene oferta.
        - sale_price (decimal, opcional): Precio actualizado de oferta.
        - is_new (bool, opcional): Indica si el producto es nuevo.
        - thumbnail (str, opcional): URL de la imagen en miniatura.
        - enabled (bool, opcional): Indica si el producto está habilitado.
        - sides (list, opcional): Lista de acompañantes con opciones actualizadas.
    """
    name = fields.Str()
    description = fields.Str()
    price = fields.Decimal(places=2)
    has_offer = fields.Bool()
    sale_price = fields.Decimal(places=2)
    is_new = fields.Bool()
    thumbnail = fields.Str()
    enabled = fields.Bool()
    sides = fields.List(fields.Nested(SideSchema))

class ListProductRequestSchema(PagedListRequestSchema):
    """
    Esquema para las opciones de paginación y búsqueda al listar productos.

    Campos:
        - `search` (str, opcional): Permite buscar productos por nombre.
    """
    search = fields.Str(required=False)
    page = fields.Int(required=False)
    per_page = fields.Int(required=False)

