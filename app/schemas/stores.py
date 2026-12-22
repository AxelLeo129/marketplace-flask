from marshmallow import Schema, fields
from app.schemas.common import PagedListRequestSchema
from app.schemas.store_categories import StoreCategorySchema
from app.schemas.stores_catalogs import StoreCatalogSchema

class StoreSchema(Schema):
    """
    Esquema base para la creación y validación de datos de una tienda.

    Campos:
        - name (str): Nombre de la tienda.
        - image_url (str): Archivo de imagen (formato URL).
    """
    name = fields.Str(required=True)
    image_url = fields.Str(required=True)

class EditStoreSchema(Schema):
    name = fields.Str()
    rating = fields.Float()
    description = fields.Str()
    latitude = fields.Float()
    longitude = fields.Float()
    address = fields.Str()
    average_price_per_person = fields.Float()
    delivery_time_minutes = fields.Int()
    categories = fields.List(fields.Nested(StoreCategorySchema))
    catalogs = fields.List(fields.Nested(StoreCatalogSchema))
    image_url = fields.Str()
    enabled = fields.Bool()

class ListStoreRequestSchema(Schema):
    """
    Esquema para las opciones de paginación y búsqueda al listar tiendas.

    Campos:
        - page (int): Número de página para la paginación.
        - per_page (int): Número de elementos por página.
        - sort_by (str): Campo por el cual se ordenan los resultados.
        - sort_order (str): Orden de clasificación (ASC o DESC).
        - `search` (str, opcional): Permite buscar tiendas por nombre.
    """
    page = fields.Int()
    per_page = fields.Int()
    sort_by = fields.Str()
    sort_order = fields.Str()
    search = fields.Str()
    favorites = fields.Bool()
    lat=fields.Float()
    lng=fields.Float()
    radius=fields.Int()


class MerchantByProductSchema(Schema):
    """
    Esquema para la búsqueda de tiendas por producto.
    
    Campos:
        - product_name (str): Nombre del producto a buscar.
        - lat (float): Latitud del cliente.
        - lng (float): Longitud del cliente.
        - radius (int): Radio de búsqueda en metros.
        - page (int): Número de página para la paginación.
        - per_page (int): Número de elementos por página.
        - sort_by (str): Campo por el cual se ordenan los resultados.
        - sort_order (str): Orden de clasificación (ASC o DESC).
    """
    product_name = fields.Str(required=True, metadata={"description": "Nombre (o parte) del producto"})
    lat          = fields.Float(required=True, metadata={"description": "Latitud del cliente"})
    lng          = fields.Float(required=True, metadata={"description": "Longitud del cliente"})
    radius       = fields.Int(load_default=5000, metadata={"description": "Radio de búsqueda en metros"})
    page         = fields.Int(load_default=1)
    per_page     = fields.Int(load_default=10)
    sort_by      = fields.Str(load_default=None)
    sort_order   = fields.Str(load_default="ASC")

class NearbyStoresRequestSchema(Schema):
    """
    Esquema para la búsqueda de tiendas por cercanía.
    
    Campos:
        - lat (float): Latitud del cliente.
        - lng (float): Longitud del cliente.
        - radius (int): Radio de búsqueda en metros.
        - page (int): Número de página para la paginación.
        - per_page (int): Número de elementos por página.
        - sort_by (str): Campo por el cual se ordenan los resultados.
        - sort_order (str): Orden de clasificación (ASC o DESC).
    """
    lat        = fields.Float(required=True, metadata={"description": "Latitud del punto de búsqueda"})
    lng        = fields.Float(required=True, metadata={"description": "Longitud del punto de búsqueda"})
    radius     = fields.Int(required=True, metadata={"description": "Radio de búsqueda en metros"})
    page       = fields.Int(load_default=1, metadata={"description": "Página para paginación"})
    per_page   = fields.Int(load_default=10, metadata={"description": "Elementos por página"})
    sort_by    = fields.Str(load_default=None, metadata={"description": "Campo para ordenar"})
    sort_order = fields.Str(load_default="ASC")