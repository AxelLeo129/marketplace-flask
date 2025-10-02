from functools import wraps
from flask_jwt_extended import get_jwt_identity
from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from bson import ObjectId
from app import mongo
from werkzeug.exceptions import HTTPException

def validate_access(endpoint_name: str, action: str):
    """
    Middleware para validar si un usuario tiene acceso a una página y sus recursos antes de ejecutar la vista.
    
    Args:
        endpoint_name (str): Nombre de la página a la que se quiere acceder.
        action (str): Acción que se quiere realizar en la página (read, create, update, delete).
    
    Returns:
        JSON: Respuesta con error 403 o 404 si no tiene acceso.
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            try:
                email = get_jwt_identity()
                user = mongo.db.users.find_one({"email": email, "_deleted": {"$ne": True}})
                if not user:
                    return jsonify({"error": "User not found"}), 404
                
                role = mongo.db.roles.find_one({"_id": ObjectId(user.get("role"))})
                if not role:
                    return jsonify({"error": "User role not found"}), 403

                # Verificar si la página existe en la base de datos
                page = mongo.db.pages.find_one({"pattern": endpoint_name})
                if not page:
                    return jsonify({"error": "Page not found"}), 404
                
                # Verificar si el rol del usuario tiene acceso a esta página
                role_pages = role.get("pages", [])
                page_access = next((p for p in role_pages if p["_id"] == str(page["_id"])), None)
                if not page_access:
                    return jsonify({"error": "Forbidden: No access to this page"}), 403

                # Validar acceso a los recursos de la página
                resource_access = page_access.get("resources", {})
                if resource_access.get("all") in ["all", "full"]:
                    return f(*args, **kwargs)
                if not resource_access.get(action):
                    return jsonify({"error": "Forbidden: No access to page resources"}), 403
                
                return f(*args, **kwargs)
            
            except Exception as e:
                if isinstance(e, HTTPException):
                    raise e
                return jsonify({"error": f"Access validation error: {str(e)}"}), 500

        return wrapper
    return decorator
