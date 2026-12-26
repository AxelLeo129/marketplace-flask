import re
from datetime import datetime
from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.schemas.common import PagedListRequestSchema
from app.utils.enums import SortOrder
from app.utils.fcm import get_order_status_notification, build_customer_notification
from app.schemas.orders import CreateOrderSchema, ListOrdersRequestSchema, UpdateOrderStatusSchema, HistoryOrderRequestSchema
from app.schemas.enums import OrderType 
from app.utils.bson import oid_to_string
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.firebase import send_notification_to_store, send_notification_to_user
from app.utils.response import format_response
from app.utils.permissions import can_access_order, can_access_store, get_current_user, is_platform_admin
from app.utils.utilities import convert_decimal_to_float
from . import api_bp
from app import mongo

@api_bp.route("/orders")
class Orders(MethodView):
    """
    Crea una nueva orden
    """
    decorators = [jwt_required()]

    # Función para filtrar la información relevante y calcular subtotal correctamente
    def filter_cart_products(self, cart):
        """
        Filtra y procesa los productos en el carrito dado, incluyendo sides y opciones seleccionadas.

        Args:
            cart (list): Lista de diccionarios que representan los artículos en el carrito. 
                        Cada diccionario debe contener:
                - "product_id" (str): ID del producto.
                - "quantity" (int): Cantidad del producto.
                - "sides" (list, opcional): Lista de diccionarios con:
                    - "side_id" (str): ID del side.
                    - "options" (list): Lista de objetos con:
                        - "_id" (str): ID de la opción.
                        - "quantity" (int): Cantidad seleccionada de la opción.

        Returns:
            tuple:
                - selected_products (list): Lista de productos con detalles completos y cálculos de precio.
                - subtotal (float): Subtotal total del carrito.
        """
        selected_products = []
        subtotal = 0  # Inicializar el subtotal

        for cart_item in cart:
            product_id = ObjectId(cart_item["product_id"])
            selected_product = mongo.db.products.find_one({"_id": product_id, "_deleted": {"$ne": True}})
            if not selected_product:
                continue  # Producto no encontrado

            quantity = cart_item["quantity"]

            # Calcular el precio del producto considerando si tiene oferta
            has_offer = selected_product.get("has_offer", False)
            sale_price = selected_product.get("sale_price", 0)
            price = selected_product.get("price", 0)

            product_price = sale_price if has_offer else price            
            total_product_price = product_price * quantity
            subtotal += total_product_price  # Agregar al subtotal

            # Filtrar sides seleccionados
            selected_sides = []
            for selected_side in cart_item.get("sides", []):
                side_id = ObjectId(selected_side["side_id"])
                product_side = next((s for s in selected_product.get("sides", []) if s["_id"] == side_id), None)

                if not product_side:
                    continue  # Side no encontrado

                # Filtrar opciones seleccionadas dentro del side
                selected_options = []
                for option_data in selected_side["options"]:
                    option_id = ObjectId(option_data["_id"])
                    option_quantity = option_data.get("quantity", 1)  # Si no se especifica, por defecto es 1
                    
                    option = next((opt for opt in product_side["options"] if opt["_id"] == option_id), None)
                    if not option:
                        continue  # Opción no encontrada

                    option_price = option["price"] * option_quantity  # Multiplicar por la cantidad seleccionada
                    subtotal += option_price  # Agregar al subtotal

                    selected_options.append({
                        "_id": str(option["_id"]),
                        "name": option["name"],
                        "price": option["price"],  # Precio unitario
                        "quantity": option_quantity,  # Cantidad de esta opción seleccionada
                        "total_price": round(option_price, 2)  # Precio total considerando la cantidad
                    })

                # Solo agregar el side si tiene opciones seleccionadas
                if selected_options:
                    selected_sides.append({
                        "_id": str(product_side["_id"]),
                        "name": product_side["name"],
                        "description": product_side["description"],
                        "required": product_side["required"],
                        "limit": product_side["limit"],
                        "options": selected_options
                    })

            # Construir objeto de producto filtrado
            selected_products.append({
                "_id": str(selected_product["_id"]),
                "name": selected_product["name"],
                "description": selected_product.get("description", ''),
                "price": product_price,
                "has_offer": selected_product.get("has_offer", False),
                "sale_price": selected_product.get("sale_price", 0),
                "thumbnail": selected_product["thumbnail"],
                "quantity": quantity,
                "total_price": round(total_product_price, 2),  # Precio total por cantidad
                "sides": selected_sides
            })

        return selected_products, round(subtotal, 2)

    @validate_access("/orders", "create")
    @api_bp.arguments(CreateOrderSchema)
    def post(self, order_data: CreateOrderSchema):
        """
        Crea una nueva orden con la información del usuario y los productos seleccionados.
        
        - Valida cupones y actualiza su estado si alcanza el límite de uso.
        - Calcula subtotales, impuestos y totales.
        - Genera un número de orden único y autoincremental.

        Args:
            order_data (CreateOrderSchema): Datos de la orden.

        Returns:
            JSON: Respuesta con el ID de la orden creada.
        """
        try:
            user_email = get_jwt_identity()
            order_type = order_data.get("order_type", OrderType.DELIVERY)
            user = mongo.db.users.find_one({"email": user_email, "_deleted": {"$ne": True}})
            if not user:
                return format_response(404, {"error": "User not found"}, "Not Found")

            store = mongo.db.stores.find_one({"_id": ObjectId(order_data["store"]), "_deleted": {"$ne": True}})
            if not store:
                return format_response(404, {"error": "Store not found"}, "Not Found")

            if order_type == OrderType.DELIVERY:
              addresses = user.get("addresses", [])
              if len(addresses) == 0:
                 return format_response(400, {"error": "Address not found"}, "Bad Request")
            
              address_found = next((a for a in addresses if a["_id"] == ObjectId(order_data["address"])), None)
              if not address_found:
                return format_response(400, {"error": "Address not found"}, "Bad Request")    

            # 🚀 Obtener número de orden autoincremental
            last_order = mongo.db.orders.find_one({}, sort=[("order_number", -1)])
            order_number = (last_order["order_number"] + 1) if last_order else 1
            order_data = convert_decimal_to_float(order_data)

            selected_products, subtotal = self.filter_cart_products(order_data["cart"])

            # 📌 Aplicar lógica de cupones
            coupon_discount = 0
            if order_data.get("coupon_code"):
                coupon = mongo.db.coupons.find_one({"code": order_data["coupon_code"], "enabled": True, "_deleted": {"$ne": True}})

                if not coupon:
                    return format_response(404, {"error_code": "COUPON_NOT_FOUND", "not-fount": "Coupon not found" }, "Entity not found")

                current_date = datetime.utcnow()

                # 🔍 Validar si el cupón ha expirado
                if current_date < coupon["start_date"] or current_date > coupon["end_date"]:
                    return format_response(400, { "error_code": "COUPON_EXPIRED", "error": "Coupon is expired or not yet valid"}, "Bad Request")

                # 🔍 Validar si la orden cumple con el mínimo requerido
                if subtotal < coupon["min_order_value"]:
                    return format_response(400, {"error_code": "MIN_ORDER_VALUE_NOT_MET", "error": "Minimum order value not met",  "data": { "min": coupon["min_order_value"]}}, "Bad Request",)

                # 🔍 Validar si el cupón aún tiene usos disponibles
                if coupon["max_uses"] <= 0:
                    return format_response(400, { "error_code": "COUPON_USAGE_LIMIT_REACHED", "error": "Coupon usage limit reached"}, "Bad Request")

                # 🔍 Validar uso del usuario si el cupón no permite múltiples usos
                if not coupon["multiple_uses_per_user"]:
                    user_coupon_usage = mongo.db.orders.count_documents({
                        "customer_id": order_data["customer_id"],
                        "coupon_code": coupon["code"]
                    })
                    if user_coupon_usage > 0:
                        return format_response(400, {"error_code": "COUPON_ALREADY_USED", "error": "User has already used this coupon"}, "Bad Request")

                # 📌 Calcular descuento
                if coupon["type"] == "percentage":
                    coupon_discount = min(subtotal * (coupon["value"] / 100), coupon["max_discount"])
                elif coupon["type"] == "fixed":
                    coupon_discount = min(coupon["value"], coupon["max_discount"])

                # 📌 Reducir usos disponibles del cupón
                mongo.db.coupons.update_one({"_id": coupon["_id"]}, {"$inc": {"max_uses": -1}})

            # 📌 Calcular totales
            tax = (subtotal- coupon_discount) * 0.07  # 12% de impuestos (ejemplo)
            shipping_cost = mongo.db.config.find_one({"key": "shipping_cost"})["value"]
            total = subtotal - coupon_discount + tax + (shipping_cost if order_type == OrderType.DELIVERY else 0)
            

            # 📌 Crear orden
            new_order = {
                "order_number": order_number,
                "user_id": ObjectId(user["_id"]),
                "cart": selected_products,
                "subtotal": round(subtotal, 2),
                "discount": round(coupon_discount, 2),
                "tax": round(tax, 2),
                "shipping_cost": round(shipping_cost, 2),
                "total": round(total, 2),
                "status": "pending",
                "created_at": now(),
                "customer": {
                    "_id": ObjectId(user["_id"]),
                    "name": f"{user["first_name"]} {user["last_name"]}",
                    "email": user["email"],
                    "phone": user["phone"]
                },
                "order_type": order_type.value,                
                "address": {**(address_found if order_type == OrderType.DELIVERY else {"address": store.get("address", '')}) },
                "store": ObjectId(order_data["store"])
            }
            
            result = mongo.db.orders.insert_one(new_order)
            created_order = mongo.db.orders.find_one({"_id": result.inserted_id})
            
            send_notification_to_store(
                store_id=order_data["store"],
                title="Nueva orden",
                body=f"Se ha creado la orden #{order_number}."
            )

            customer_notification=build_customer_notification('pending', new_order)    
            custom_data={
              "notification_event": "orders",
              "order_id": str(created_order['_id'])
            }        
            send_notification_to_user(
                user_id=new_order["customer"]['_id'],
                title=customer_notification['title'],
                body=customer_notification['body'],
                custom_data=custom_data
            )

            return format_response(201, { "order": oid_to_string(created_order) }, "Order created successfully")

        except Exception as e:
            return format_response(500, {"error": f"Error creating order: {str(e)}"}, "Internal Server Error")
        
@api_bp.route("/orders/<string:order_id>")
class OrdersDetails(MethodView):
    """
    Obtiene y actualiza los detalles de una orden específica.
    """

    decorators = [jwt_required()]

    @validate_access("/orders", "update")
    @api_bp.arguments(UpdateOrderStatusSchema)
    def patch(self, order_data: UpdateOrderStatusSchema, order_id: str):
        """
        Actualiza el estado de una orden, validando la transición entre estados.

        Args:
            order_data (UpdateOrderSchema): Datos con el nuevo estado de la orden.
            order_id (str): ID de la orden a actualizar.

        Returns:
            JSON: Mensaje de éxito o error si la transición no es válida.
        """
        user = get_current_user()
        if not user:
            return format_response(404, {"error": "User not found"}, "Not Found")
        try:
            order = mongo.db.orders.find_one({"_id": ObjectId(order_id)})
            if not order:
                return format_response(404, {"error": "Order not found"}, "Not Found")

            if not can_access_store(user, order["store"]):
                return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

            current_status = order["status"]
            new_status = order_data["status"]

            # Obtener estados de la configuración en la BD
            config = mongo.db.config.find_one({"key": "order_states"})
            if not config:
                return format_response(500, {"error": "Order states configuration missing"}, "Internal Server Error")

            allowed_transitions = config.get("states", {})

            # Validar si el estado actual existe en la configuración
            if current_status not in allowed_transitions:
                return format_response(400, {"error": f"Invalid current state '{current_status}'"}, "Bad Request")

            # Validar si el nuevo estado está permitido
            if new_status not in allowed_transitions[current_status]:
                return format_response(400, {"error": f"Invalid state transition from '{current_status}' to '{new_status}'"}, "Bad Request")

            update_data = {
                "status": new_status, 
                "updated_at": now()
            }

            if new_status == "rejected" and not order_data.get("rejection_reason"):
                return format_response(400, {"error": "Rejection reason is required"}, "Bad Request")
            elif new_status == "rejected":
                update_data["rejection_reason"] = order_data["rejection_reason"]

            # Actualizar el estado de la orden
            mongo.db.orders.update_one({"_id": ObjectId(order_id)}, {"$set": update_data})

            title_body = get_order_status_notification(new_status, order, order_data.get("rejection_reason"))
            found_order = mongo.db.orders.find_one({"_id": ObjectId(order_id)})

            send_notification_to_store(
                store_id=order["store"],
                title=title_body["title"],
                body=title_body["body"]
            )

            custom_data={
              'notification_event': 'orders',
              "order_id": str(found_order['_id'])
            }
            
            customer_notification=build_customer_notification(new_status, found_order,  order_data.get("rejection_reason"))
            send_notification_to_user(
                user_id=str(found_order["customer"]['_id']),
                title=customer_notification["title"],
                body=customer_notification["body"],
                custom_data=custom_data
            )

            return format_response(200, {"message": "Order status updated successfully"}, "Success")    

        except Exception as e:
            print(f"Error al actualizar orden: {e}")
            return format_response(500, {"error": f"Error updating order: {str(e)}"}, "Internal Server Error")

    @validate_access("/orders", "read")
    def get(self, order_id: str):
        """
        Obtiene los detalles de una orden específica.

        Args:
            order_id (str): ID de la orden.

        Returns:
            JSON: Datos completos de la orden.
        """
        order = mongo.db.orders.find_one({"_id": ObjectId(order_id)})
        if not order:
            return format_response(404, {"error": "Order not found"}, "Not Found")

        user = get_current_user()
        if not user or not can_access_order(user, order):
            return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

        # 2. Hago lookup de la tienda proyectando sólo name e image_url
        store = mongo.db.stores.find_one(
            { "_id": ObjectId(order["store"]), "_deleted": {"$ne": True} },
            { "name": 1, "image_url": 1, "address": 1, "rating": 1 }  # sólo estos campos
        )
        # 3. Reemplazo el campo store por un objeto con name + thumbnail
        if store:
            order["store"] = {
                "_id": str(store["_id"]),
                "name": store["name"],
                "image_url": store.get("image_url"),
                "address": store.get("address"),
                "rating": store.get("rating", 0)  # Asignar 0 si no hay rating
            }

        return format_response(200, order, "Order details retrieved successfully")
    
@api_bp.route("/orders/in-progress/<string:store_id>")
class OrdersInProgress(MethodView):
    """
    Recupera las órdenes en curso de una tienda.
    """    

    decorators = [jwt_required()]

    @validate_access("/orders", "read")
    @api_bp.arguments(ListOrdersRequestSchema, location="query")
    def get(self, filters: ListOrdersRequestSchema, store_id: str):
        """
        Obtiene las órdenes en curso de una tienda (estados: pendiente, aceptada, lista para recoger),
        con paginación y búsqueda opcional.

        Args:
            filters (ListOrdersRequestSchema): Parámetros de filtro, incluye `store_id`, `page`, `per_page`, `search`.

        Returns:
            JSON: Lista paginada de órdenes activas.
        """
        user = get_current_user()
        if not user or not can_access_store(user, store_id):
            return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

        # Parámetros de paginación
        page = int(filters.get("page", 1))
        per_page = int(filters.get("per_page", 10))
        search = filters.get("search")
        sort_by = filters.get("sort_by") or "created_at"
        sort_order = filters.get("sort_order") or SortOrder.DESC

        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC

        sort_direction = sort_order.value
        skip = (page - 1) * per_page

        # Filtro base
        filter_criteria = {
            "store": ObjectId(store_id),
            "status": {"$in": ["pending", "accepted", "ready_to_pick_up"]}
        }

        # Si hay búsqueda, aplicar regex sobre `order_number` o `customer_name`
        if search:
            regex_search = {"$regex": re.escape(search), "$options": "i"}
            filter_criteria["$or"] = [
                {"order_number": regex_search}
            ]

        # Pipeline de agregación con paginación
        pipeline = [
            {"$match": filter_criteria},
            {"$sort": {sort_by: sort_direction}},
            {"$facet": {
                "totalData": [{"$skip": skip}, {"$limit": per_page}],
                "totalCount": [{"$count": "count"}]
            }}
        ]

        results = list(mongo.db.orders.aggregate(pipeline))

        # Extraer los datos procesados
        orders = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        # Retornar la respuesta con formato
        return format_response(200, {
            "items": orders,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Orders retrieved successfully")

@api_bp.route("/orders/store-history/<string:store_id>")
class OrdersStoreHistory(MethodView):
    """
    Recupera el historial de órdenes de una tienda.
    """    

    decorators = [jwt_required()]

    @validate_access("/orders", "read")
    @api_bp.arguments(HistoryOrderRequestSchema, location="query")
    def get(self, filters: HistoryOrderRequestSchema, store_id: str):
        """
        Obtiene el historial de órdenes de una tienda con paginación, búsqueda y filtro por fechas.

        Args:
            filters (HistoryOrderRequestSchema): Parámetros de filtro (`store_id`, `start_date`, `end_date`, `search`, `page`, `per_page`).

        Returns:
            JSON: Lista paginada de órdenes históricas.
        """
        user = get_current_user()
        if not user or not can_access_store(user, store_id):
            return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

        # Parámetros de paginación
        page = int(filters.get("page", 1))
        per_page = int(filters.get("per_page", 10))
        search = filters.get("search")
        sort_by = filters.get("sort_by") or "created_at"
        sort_order = filters.get("sort_order") or SortOrder.DESC

        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC

        sort_direction = sort_order.value
        skip = (page - 1) * per_page

        # Construcción de filtro base por tienda
        filter_criteria = {"store": ObjectId(store_id)}

        # Filtro por rango de fechas
        start_date = filters.get("start_date")
        end_date = filters.get("end_date")

        if start_date and end_date:
            filter_criteria["created_at"] = {
                "$gte": start_date,
                "$lte": end_date
            }

        # Buscar por texto o número
        if search:
            search = search.strip()

            or_conditions = []

            # Si el search es numérico, buscar por order_number exacto
            if search.isdigit():
                or_conditions.append({"order_number": int(search)})

            # Búsqueda en campos textuales
            regex = {"$regex": re.escape(search), "$options": "i"}
            or_conditions.extend([
                {"customer.name": regex},
                {"customer.email": regex}
            ])

            filter_criteria["$or"] = or_conditions

        # Pipeline de agregación con paginación
        pipeline = [
            {"$match": filter_criteria},
            {"$sort": {sort_by: sort_direction}},
            {"$facet": {
                "totalData": [{"$skip": skip}, {"$limit": per_page}],
                "totalCount": [{"$count": "count"}]
            }}
        ]

        results = list(mongo.db.orders.aggregate(pipeline))

        # Extraer los datos procesados
        orders = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        # Retornar la respuesta con formato
        return format_response(200, {
            "items": orders,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Orders history retrieved successfully")
    
@api_bp.route("/orders/customer-history/<string:customer_id>")
class OrdersCustomerHistory(MethodView):
    """
    Recupera el historial de órdenes de un cliente.
    """    

    decorators = [jwt_required()]

    @validate_access("/orders", "read")
    @api_bp.arguments(HistoryOrderRequestSchema, location="query")
    def get(self, filters: HistoryOrderRequestSchema, customer_id: str):
        """
        Obtiene el historial de órdenes de un cliente con paginación, búsqueda y filtro por fechas.

        Args:
            filters (HistoryOrderRequestSchema): Parámetros de filtro (`customer_id`, `start_date`, `end_date`, `search`, `page`, `per_page`).

        Returns:
            JSON: Lista paginada de órdenes históricas.
        """
        user = get_current_user()
        if not user or (str(user["_id"]) != customer_id and not is_platform_admin(user)):
            return format_response(403, {"error": "You do not have access to this resource"}, "Forbidden")

        # Parámetros de paginación
        page = int(filters.get("page", 1))
        per_page = int(filters.get("per_page", 10))
        search = filters.get("search")
        sort_by = filters.get("sort_by") or "created_at"
        sort_order = filters.get("sort_order") or SortOrder.DESC

        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC

        sort_direction = sort_order.value
        skip = (page - 1) * per_page

        # Construcción de filtro base por tienda
        filter_criteria = {
            "customer._id": ObjectId(customer_id),
            "status": {"$in": ["completed", "rejected", "canceled"]}
        }

        # Filtro por rango de fechas
        start_date = filters.get("start_date")
        end_date = filters.get("end_date")

        if start_date and end_date:
            filter_criteria["created_at"] = {
                "$gte": start_date,
                "$lte": end_date
            }

        # Si hay búsqueda, aplicar regex sobre `order_number` o `customer_name`
        if search:
            regex_search = {"$regex": re.escape(search), "$options": "i"}
            filter_criteria["$or"] = [
                {"order_number": regex_search}
            ]

        # Pipeline de agregación con paginación
        pipeline = [
            {"$match": filter_criteria},
             { "$lookup": {
                "from": "stores",
                "localField": "store",
                "foreignField": "_id",
                "as": "store_doc"
            }},
            { "$unwind": {
                "path": "$store_doc",
                "preserveNullAndEmptyArrays": True
            }},
            { "$addFields": { "store": "$store_doc" } },
            { "$project": { "store_doc": 0 } },
            {"$sort": {sort_by: sort_direction}},
            {"$facet": {
                "totalData": [{"$skip": skip}, {"$limit": per_page}],
                "totalCount": [{"$count": "count"}]
            }}
        ]

        results = list(mongo.db.orders.aggregate(pipeline))

        # Extraer los datos procesados
        orders = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        # Retornar la respuesta con formato
        return format_response(200, {
            "items": orders,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Orders history retrieved successfully")

@api_bp.route("/orders/client/in-progress")
class OrdersInProgress(MethodView):
    """
    Recupera las órdenes en curso de una tienda.
    """    

    decorators = [jwt_required()]

    @validate_access("/orders", "read")
    @api_bp.arguments(PagedListRequestSchema, location="query")
    def get(self, filters: PagedListRequestSchema):
        """
        Obtiene las órdenes en curso de una tienda (estados: pendiente, aceptada, lista para recoger),
        con paginación y búsqueda opcional.

        Args:
            filters (ListOrdersRequestSchema): Parámetros de filtro, incluye `store_id`, `page`, `per_page`, `search`.

        Returns:
            JSON: Lista paginada de órdenes activas.
        """
        # Parámetros de paginación
        page = int(filters.get("page", 1))
        per_page = int(filters.get("per_page", 10))
        sort_by = filters.get("sort_by") or "created_at"
        sort_order = filters.get("sort_order") or SortOrder.DESC

        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC

        sort_direction = sort_order.value
        skip = (page - 1) * per_page

        username = get_jwt_identity()
        user = mongo.db.users.find_one({"email": username, "_deleted": {"$ne": True}})
        if not user:
            return format_response(404, {"error": "User not found"}, "Usuario no encontrado")

        # Filtro base
        filter_criteria = {
            "user_id": user["_id"],
            "status": {"$in": ["pending", "accepted", "ready_to_pick_up"]}
        }

        # Pipeline de agregación con paginación
        pipeline = [
            {"$match": filter_criteria},
            {"$sort": {sort_by: sort_direction}},
            { "$lookup": {
                "from": "stores",
                "localField": "store",
                "foreignField": "_id",
                "as": "store_doc"
            }},
            { "$unwind": {
                "path": "$store_doc",
                "preserveNullAndEmptyArrays": True
            }},
            { "$addFields": { "store": "$store_doc" } },
            { "$project": { "store_doc": 0 } },
            {"$facet": {
                "totalData": [{"$skip": skip}, {"$limit": per_page}],
                "totalCount": [{"$count": "count"}]
            }}
        ]

        results = list(mongo.db.orders.aggregate(pipeline))

        # Extraer los datos procesados
        orders = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results and results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        # Retornar la respuesta con formato
        return format_response(200, {
            "items": orders,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Orders retrieved successfully")