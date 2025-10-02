from flask_smorest import Blueprint

auth_bp = Blueprint(
    "auth", "auth", url_prefix="/auth", description="Authentication related endpoints"
)

from . import routes
