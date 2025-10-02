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
from werkzeug.exceptions import UnprocessableEntity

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
    app.logger.error("🔥 Error detectado:", exc_info=True)
    return jsonify({"message": "Internal server error", "error": str(e)}), 500


@app.route("/ping")
def ping():
    return ("", 204)
