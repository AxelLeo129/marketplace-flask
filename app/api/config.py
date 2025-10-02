from flask.views import MethodView
from flask_jwt_extended import jwt_required

from app.utils.decorators import validate_access
from . import api_bp
from app import mongo
from app.utils.response import format_response
from app.utils.bson import oid_to_string

@api_bp.route("/config/<string:key>")
class Config(MethodView):
    """
    Config API endpoint to retrieve configuration values by key.
    """
    
    decorators = [jwt_required()]

    @validate_access("/config", "read")
    def get(self, key: str):
        """
        Retrona la configuración del sistema por clave.
        """
        config = mongo.db.config.find_one({"key": key})
        if not config:
            return format_response(500, {"error": "Congi configuration missing"}, "Internal Server Error")
        return format_response(200, oid_to_string(config), "Config retrieved successfully")