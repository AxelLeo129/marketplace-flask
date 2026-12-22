from bson import ObjectId
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_pymongo import PyMongo
from .config import get_config
from flask_smorest import Api
import logging
from flask.json.provider import DefaultJSONProvider
from datetime import date, datetime
import firebase_admin
from firebase_admin import credentials
import os
from werkzeug.exceptions import HTTPException, UnprocessableEntity

class UpdatedJSONProvider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, date) or isinstance(o, datetime):
            return o.astimezone().isoformat()
        elif isinstance(o, ObjectId):
            return str(o)
        return super().default(o)


def create_app():
    app = Flask(__name__, template_folder="templates")
    app.json = UpdatedJSONProvider(app)
    current_config = get_config()
    app.config.from_object(current_config)
    cors = CORS(app)
    jwt = JWTManager(app)
    mongo = PyMongo(app)

    @jwt.token_verification_loader
    def allow_reset_tokens_only_on_reset(_jwt_header, jwt_data):
        """
        Los tokens de cambio de contraseña (claim `needs_password_reset`) solo
        pueden usarse en /auth/reset-password; en cualquier otro endpoint se rechazan.
        """
        if jwt_data.get("needs_password_reset"):
            return request.endpoint == "auth.reset_password"
        return True

    @jwt.token_verification_failed_loader
    def reset_token_rejected(_jwt_header, _jwt_data):
        return jsonify({"message": "This token can only be used to reset the password"}), 403

    # — Aquí creamos el índice de geolocalización (sólo se ejecutará una vez) —
    with app.app_context():
        mongo.db.stores.create_index(
            [("location", "2dsphere")],
            background=True
        )

    # Inicializar Firebase Admin SDK
    firebase_cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH", os.path.join(os.path.dirname(__file__), "serviceAccountKey.json"))

    if not firebase_admin._apps:
        cred = credentials.Certificate(firebase_cred_path)
        firebase_admin.initialize_app(cred)
        app.logger.info("✅ Firebase Admin inicializado.")

    logging.basicConfig(
        level=logging.INFO,  # Puedes cambiar a DEBUG para más detalles
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    
    app.logger.info("🚀 Flask app initialized!")

    @app.errorhandler(UnprocessableEntity)
    def handle_422(err):
        return jsonify({
            "error": "Datos inválidos",
            "details": err.data.get("messages", {})
        }), 422

    return app, cors, jwt, mongo


app, cors, jwt, mongo = create_app()

from .auth import auth_bp
from .api import api_bp

api = Api(app)
api.spec.components.security_scheme(
    "BearerAuth",
    {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",  # Optional, only if you want to specify the format,
        "description": "Input your Bearer token in the following format - Bearer {your_token_here}",
    },
)
api.register_blueprint(auth_bp)
api.register_blueprint(api_bp)

@app.before_request
def log_request_info():
    app.logger.info(f"📢 Request: {request.method} {request.path}")

# Error handling
@app.errorhandler(Exception)
def internal_server_error(e):
    # Los errores HTTP (404, 405...) conservan su código original
    if isinstance(e, HTTPException):
        return jsonify({"message": e.description}), e.code
    app.logger.error("🔥 Error detectado:", exc_info=True)
    body = {"message": "Internal server error"}
    if app.config.get("DEBUG"):
        body["error"] = str(e)  # el detalle solo se expone en desarrollo
    return jsonify(body), 500


@app.route("/ping")
def ping():
    return ("", 204)
