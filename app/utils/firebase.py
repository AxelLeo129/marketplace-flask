from bson import ObjectId
from firebase_admin import messaging
from app import mongo

def send_notification_to_store(store_id, title, body):
    """
    Envía una notificación FCM a todos los dispositivos asociados a una tienda específica.

    Esta función obtiene todos los tokens válidos registrados en la colección `fcmtoken`
    para una tienda y envía una notificación individual a cada uno.

    Args:
        store_id (str | ObjectId): ID de la tienda a notificar.
        title (str): Título de la notificación.
        body (str): Cuerpo del mensaje de la notificación.

    Returns:
        None
    """
    try:
        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            topic=f"stores_{store_id}"
        )
        response = messaging.send(message)
        print(f"✅ Notificación enviada a {store_id} → {response}")
    except Exception as e:
        print(f"❌ Error al enviar a {token}: {e}")
        

def send_notification_to_user(user_id, title, body, custom_data):
    """
    Envía una notificación FCM a todos los dispositivos asociados a un usuario específico.

    Aunque actualmente no se usa en producción (solo se notifican tiendas),
    esta función puede ser utilizada si se habilitan las notificaciones para clientes/usuarios.

    Args:
        user_id (str | ObjectId): ID del usuario a notificar.
        title (str): Título de la notificación.
        body (str): Cuerpo del mensaje de la notificación.

    Returns:
        None
    """
    print(f"Enviando notificacion customer")
    tokens = [doc["token"] for doc in mongo.db.fcmtoken.find({
        "user_id": str(user_id),
        "_deleted": {"$ne": True}
    })]
    for token in tokens:
        try:
            message = messaging.send(messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data=custom_data,
                token=token
            ))
            print(f"✅ Notificación enviada a {token} → {message}")
        except Exception as e:
            print(f"❌ Error al enviar a {token}: {e}")
