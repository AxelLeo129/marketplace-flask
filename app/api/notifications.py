from flask.views import MethodView
from flask_jwt_extended import jwt_required
from app.schemas.fcm import FCMTokenSchema
from bson import ObjectId
from app import mongo
from app.utils.datetime import now
from app.utils.response import format_response
from app.utils.permissions import get_current_user
from . import api_bp
from firebase_admin import messaging

@api_bp.route("/subscribe")
class FCMSubscribe(MethodView):
    """
    Endpoint protegido para registrar un token FCM.

    Registra el token FCM de un usuario autenticado en la colección `fcmtoken`.
    Si el token ya existe, no lo duplica.
    Para usuarios con tiendas, suscribe el token a los topics correspondientes.

    Requiere JWT Bearer Token.

    Método:
        POST /subscribe

    JSON Body:
        {
            "token": "fcm_token_actual",
            "user_id": "663fabc123456..."
        }

    Response:
        201 Created
        {
            "entity_id": "663fabc123456..."
        }
    """
    decorators = [jwt_required()]

    @api_bp.arguments(FCMTokenSchema)
    def post(self, data: FCMTokenSchema):
        token = data["token"]

        # El usuario sale del token JWT, nunca del body: así nadie puede registrar
        # su dispositivo a nombre de otro usuario o tienda.
        user = get_current_user()
        if not user:
            return format_response(404, {"NotFound": "User not found"}, "Entity not found")

        if data.get("user_id") and data["user_id"] != str(user["_id"]):
            return format_response(403, {"error": "user_id does not match the authenticated user"}, "Forbidden")

        user_id = str(user["_id"])

        role = mongo.db.roles.find_one({"_id": ObjectId(user.get("role"))})
        if not role:
            return format_response(404, {"NotFound": "Role not found"}, "Entity not found")

        role_key = role.get("name", "")

        # Buscar si ya existe el token exacto para este usuario
        existing_token = mongo.db.fcmtoken.find_one({
            "token": token,
            "user_id": user_id,
            "_deleted": {"$ne": True}
        })

        if not existing_token:
            mongo.db.fcmtoken.insert_one({
                "token": token,
                "user_id": user_id,
                "type": "user" if role_key == "customer" else "store",
                "_deleted": False,
                "created_at": now(),
                "updated_at": now()
            })

        # Si el usuario tiene tiendas asociadas, suscribimos a los topics
        if role_key != "customer":
            user_stores = user.get("stores", [])
            for store_id in user_stores:
                try:
                    topic = f"stores_{store_id}"
                    messaging.subscribe_to_topic([token], topic)
                except Exception as e:
                    print(f"⚠️ Error al suscribirse al topic '{topic}': {e}")

        return format_response(201, {"entity_id": user_id}, "Subscribed")

# @api_bp.route("/unsubscribe/<string:token_id>")
# class FCMUnsubscribe(MethodView):
#     """
#     Endpoint protegido para eliminar una suscripción FCM específica.

#     Este endpoint elimina físicamente un token de la colección `fcmtoken` 
#     a través de su `_id`. Solo debe usarse cuando la sesión se cierra 
#     o cuando se quiere invalidar manualmente el token.

#     Requiere autenticación JWT.

#     Método:
#         DELETE /unsubscribe/<token_id>

#     Response:
#         200 OK
#         {
#             "message": "Unsubscribed"
#         }
#     """
#     decorators = [jwt_required()]

#     def delete(self, token_id: str):
#         mongo.db.fcmtoken.delete_one({"_id": ObjectId(token_id)})
#         return format_response(200, {}, "Unsubscribed")
