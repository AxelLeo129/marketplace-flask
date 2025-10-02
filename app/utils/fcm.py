from app.schemas.enums import OrderType 

def get_order_status_notification(status: str, order: dict, rejection_reason: str = None):
    """
    Genera el título y el cuerpo de una notificación según el estado actualizado de una orden.

    Esta función devuelve un diccionario con el título y el mensaje apropiado
    para una notificación push, en función del nuevo estado de la orden.

    Args:
        status (str): El nuevo estado de la orden (e.g. "accepted", "completed").
        order (dict): Diccionario que contiene los datos de la orden, incluyendo:
            - order_number (str | int): Número identificador de la orden.
            - store_name (str, opcional): Nombre de la tienda. Si no se proporciona, se usa "la tienda".
        rejection_reason (str, opcional): Motivo del rechazo de la orden. Solo requerido si el estado es "rejected".

    Returns:
        dict: Diccionario con dos claves:
            - title (str): El título de la notificación.
            - body (str): El cuerpo del mensaje de la notificación.
    """
    order_number = order["order_number"]
    store_name = order.get("store_name", "la tienda")  # Si no está en orden, lo ignoramos

    templates = {
        "accepted": {
            "title": f"La orden #{order_number} fue aceptada",
            "body": f"La orden #{order_number} fue aceptada por {store_name}"
        },
        "ready_to_pick_up": {
            "title": f"La orden #{order_number} está lista",
            "body": f"La orden #{order_number} está lista para la entrega"
        },
        "completed": {
            "title": f"La orden #{order_number} fue entregada",
            "body": f"La orden #{order_number} ha sido entregada con éxito"
        },
        "canceled": {
            "title": f"La orden #{order_number} fue cancelada",
            "body": f"La orden #{order_number} ha sido cancelada"
        },
        "rejected": {
            "title": f"La orden #{order_number} fue rechazada",
            "body": f"La orden #{order_number} fue rechazada por: \"{rejection_reason}\""
        }
    }

    return templates.get(status, {
        "title": f"Orden #{order_number} actualizada",
        "body": f"La orden #{order_number} ha cambiado de estado a '{status}'"
    })

def build_customer_notification(status: str, order: dict, rejection_reason: str = None):
    """
    Genera el título y el cuerpo de una notificación según el estado actualizado de una orden.

    Esta función devuelve un diccionario con el título y el mensaje apropiado
    para una notificación push, en función del nuevo estado de la orden.

    Args:
        status (str): El nuevo estado de la orden (e.g. "accepted", "completed").
        order (dict): Diccionario que contiene los datos de la orden, incluyendo:
            - order_number (str | int): Número identificador de la orden.
            - store_name (str, opcional): Nombre de la tienda. Si no se proporciona, se usa "la tienda".
        rejection_reason (str, opcional): Motivo del rechazo de la orden. Solo requerido si el estado es "rejected".

    Returns:
        dict: Diccionario con dos claves:
            - title (str): El título de la notificación.
            - body (str): El cuerpo del mensaje de la notificación.
    """
    order_number = order["order_number"]
    store_name = order.get("store_name", "la tienda")  # Si no está en orden, lo ignoramos
    order_type = order.get("order_type")

    templates = {
        "pending": {
           "title": f"Confirmación de Pedido {order_number}",
            "body": f"📲 ¡Recibimos tu pedido! 🎉 Estamos preparando todo para ti con mucho sabor"
        },
        "accepted": {
            "title": f"Pedido #{order_number} en Preparación",
            "body": f"🍳 Estamos cocinando tu pedido con todo el sabor de Yoi. Pronto saldrá para ti." if order_type == OrderType.DELIVERY.value else f"🔪 ¡Estamos preparando tu pedido! Te avisaremos en cuanto esté listo para retirar."
        },
        "ready_to_pick_up": {
            "title": f"Pedido #{order_number} en camino" if order_type == OrderType.DELIVERY.value else f"Pedido #{order_number} Listo para Retiro",
            "body": f"🚗 ¡Tu pedido va en camino! Estará contigo muy pronto. ¡Prepárate para disfrutar!" if order_type == OrderType.DELIVERY.value else "📦 ¡Tu pedido está listo! Puedes pasar a recogerlo cuando gustes."
        },
        "completed": {
            "title": f"Pedido #{order_number} entregado",
            "body": f"🥢 ¡Buen provecho! Tu pedido fue entregado. Déjanos tu opinión, ¡nos ayuda a seguir mejorando!" if order_type == OrderType.DELIVERY.value else f"🙌 Gracias por tu visita. ¿Cómo estuvo tu pedido? Tu opinión nos importa mucho."
        },
        "canceled": {
            "title": f"La orden #{order_number} fue cancelada",
            "body": f"La orden #{order_number} ha sido cancelada"
        },
        "rejected": {
            "title": f"La orden #{order_number} fue rechazada",
            "body": f"La orden #{order_number} fue rechazada por: \"{rejection_reason}\""
        }
    }

    return templates.get(status, {
        "title": f"Orden #{order_number} actualizada",
        "body": f"La orden #{order_number} ha cambiado de estado a '{status}'"
    })
