"""
Módulo para la configuración y carga inicial de la base de datos en MongoDB.

Este script se encarga de:
- Conectar a la base de datos de MongoDB.
- Crear las colecciones necesarias si no existen.
- Insertar datos iniciales en algunas colecciones si están vacías.

Uso:
    poetry run python app/setup_db.py
"""
from pymongo import MongoClient
from app.utils.db import APPS_DATA, ROLES_DATA, COLLECTIONS, CONFIG_DATA
from app.config import get_config

# Conectar a la base de datos
client = MongoClient(get_config().MONGO_URI)
db = client.get_database(get_config().MONGO_DB)

def is_collection_empty(collection_name: str) -> bool:
    """
    Verifica si una colección está vacía.

    Args:
        collection_name (str): Nombre de la colección a verificar.

    Returns:
        bool: True si la colección está vacía, False en caso contrario.
    """
    return db[collection_name].count_documents({}) == 0
        
def insert_seeds(collection: str, data: list) -> None:
    """
    Inserta datos iniciales (seeds) en una colección si está vacía.

    Args:
        collection (str): Nombre de la colección en la base de datos.
        data (list): Lista de documentos a insertar en la colección.
    
    Returns:
        None
    """
    if is_collection_empty(collection_name=collection):
        print(f"Seeding '{collection}' collection...")
        db[collection].insert_many(data)
        print(f"✅ '{collection}' seeded.")

def create_collections() -> None:
    """
    Crea las colecciones necesarias en la base de datos si no existen.

    Recorre la lista de colecciones definidas en `COLLECTIONS` y las crea
    en la base de datos si aún no están presentes.

    Returns:
        None
    """
    existing_collections = db.list_collection_names()
    for collection in COLLECTIONS:
        if collection not in existing_collections:
            db.create_collection(collection)
            print(f"✅ Colección '{collection}' creada.")

def main() -> None:
    """
    Ejecuta la configuración de la base de datos y la carga de datos iniciales.

    - Crea las colecciones si no existen.
    - Inserta los datos iniciales en las colecciones `apps` y `roles` si están vacías.

    Returns:
        None
    """
    print("📌 Iniciando configuración de la base de datos...")
    create_collections()
    insert_seeds(collection="apps", data=APPS_DATA)
    insert_seeds(collection="roles", data=ROLES_DATA)
    insert_seeds(collection="config", data=CONFIG_DATA)
    print("🚀 Configuración de la base de datos completada.")

if __name__ == "__main__":
    main()
