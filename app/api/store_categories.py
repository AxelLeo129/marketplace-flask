from bson import ObjectId
from flask.views import MethodView
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.schemas.store_categories import StoreCategorySchema, BaseStoreCategorySchema, ListCategoryRequestSchema
from app import mongo
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app.utils.response import format_response
from app.utils.datetime import now, get_tz
from . import api_bp


@api_bp.route("/store-categories")
class StoreCategory(MethodView):
    """
    Clase para manejar las categorías de tiendas.
    """

    decorators = [jwt_required()]

    @validate_access("/store-categories", "read")
    @api_bp.arguments(ListCategoryRequestSchema, location="query")
    def get(self, pagination_options: ListCategoryRequestSchema):
        try:
            # Leer valores opcionales
            page = pagination_options.get("page")
            per_page = pagination_options.get("per_page")
            search = pagination_options.get("search")
            product_name = pagination_options.get("product_name")
            has_offer = pagination_options.get("has_offer")
            is_new = pagination_options.get("is_new")

            # Definir ordenamiento por defecto
            sort_by = pagination_options.get("sort_by") or "created_at"
            sort_order = pagination_options.get("sort_order") or SortOrder.DESC
            if isinstance(sort_order, str):
                try:
                    sort_order = SortOrder[sort_order.upper()]
                except KeyError:
                    sort_order = SortOrder.DESC
            sort_direction = sort_order.value


            # Construir query base
            category_query = {
                "_deleted": {"$ne": True}
            }
            if search:
                category_query["name"] = {"$regex": search, "$options": "i"}

            # Obtener categorías (todas o paginadas)
            if page and per_page:
                skip = (page - 1) * per_page
                total_items = mongo.db.categories.count_documents(category_query)
                categories_cursor = mongo.db.categories.find(category_query).sort(sort_by, sort_direction).skip(skip).limit(per_page)
                total_pages = (total_items + per_page - 1) // per_page
            else:
                categories_cursor = (
                    mongo.db.categories.find(category_query)
                    .sort(sort_by, sort_direction)
                )
                total_items = mongo.db.categories.count_documents(category_query)
                total_pages = 1
                page = 1
                per_page = total_items

            categories = list(categories_cursor)

            # Helper para consultar productos
            def fetch_products(prod_ids: list) -> list:
                if not prod_ids:
                    return []
                query = {
                    "_id": {"$in": prod_ids},
                    "_deleted": {"$ne": True}
                }
                if product_name:
                    query["name"] = {"$regex": product_name, "$options": "i"}
                if has_offer is not None:
                    query["has_offer"] = has_offer
                if is_new is not None:
                    query["is_new"] = is_new

                return list(mongo.db.products.find(query, {
                    "_id": 1, "name": 1, "price": 1, "thumbnail": 1,
                    "sale_price": 1, "is_new": 1, "has_offer": 1,
                    "enabled": 1, "description": 1
                }))

            # Procesar categorías con sus productos
            final_categories = []
            for cat in categories:
                product_ids = cat.get("products", [])
                filtered_products = fetch_products(product_ids)

                if product_name or has_offer is not None or is_new is not None:
                    if filtered_products:
                        cat["products"] = filtered_products
                        final_categories.append(cat)
                else:
                    cat["products"] = filtered_products
                    final_categories.append(cat)

            return format_response(200, {
                "items": final_categories,
                "total_items": total_items,
                "total_pages": total_pages,
                "current_page": page,
                "per_page": per_page,
            }, "Categories retrieved successfully")

        except Exception as e:
            return format_response(
                500,
                {"error": f"Error retrieving categories: {str(e)}"},
                "Internal Server Error"
            )

    @validate_access("/store-categories", "create")
    @api_bp.arguments(BaseStoreCategorySchema)
    def post(self, data: BaseStoreCategorySchema):
        """
        Crea una categoría de tienda.

        Request Body:
            - name (str): Nombre de la categoría.

        Returns:
            JSON: Mensaje de éxito si se creó correctamente.
        """
        try:
            category_name = data.get("name")
            order = data.get("order")

            category_found = mongo.db.categories.find_one({"name": category_name, "_deleted": {"$ne": True}})
            if category_found:
                return format_response(400, {"conflict": ["Category already exists"]}, "Bad Request")

            result = mongo.db.categories.insert_one({ 
                    "name": category_name,
                    "created_at": now(),
                    "created_by": get_jwt_identity(),
                    "enabled": True,
                    "_deleted": False,
                    "products": [],
                    "order": order
                })
            return format_response(201, {"entity_id": str(result.inserted_id)}, "Category created successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error creating store category: {str(e)}"]}, "Internal Server Error")
        
@api_bp.route("/store-categories/<string:category_id>")
class StoreCategoryDetails(MethodView):

    """
    Elimina y actualiza una categoría de tienda.
    """

    decorators = [jwt_required()]

    @validate_access("/store-categories", "delete")
    def delete(self, category_id: str):
        """
        Elimina todas las categorías de una tienda.

        Args:
            store_id (str): ID de la tienda.

        Returns:
            JSON: Mensaje de éxito si se eliminaron correctamente.
        """
        try:
            category_found = mongo.db.categories.find_one({"_id": ObjectId(category_id), "_deleted": {"$ne": True}})
            if not category_found:
                return format_response(404, {"not-found": ["Category not found"]}, "Not Found")

            result = mongo.db.categories.update_one(
                {"_id": ObjectId(category_id)},
                {"$set": {"_deleted": True}}
            )

            if result.modified_count > 0:
                return format_response(200, {"entity_id": category_id}, "Category deleted successfully")
            else:
                return format_response(200, {"entity_id": category_id}, "No changes made to the category")
        except Exception as e:
            return format_response(500, {"general": [f"Error retrieving store category: {str(e)}"]}, "Internal Server Error")

    @validate_access("/store-categories", "read")
    def get(self, category_id: str):
        """
        Obtiene una categoría de tienda por su ID.

        Args:
            category_id (str): ID de la categoría.

        Returns:
            JSON: Datos de la categoría.
        """
        try:
            category_found = mongo.db.categories.find_one({"_id": ObjectId(category_id), "_deleted": {"$ne": True}})
            if not category_found:
                return format_response(404, {"not-found": ["Category not found"]}, "Not Found")

            product_ids = category_found.get("products", [])
            category_found["products"] = list(mongo.db.products.find({"_id": {"$in": product_ids}}, {"_id": 1, "name": 1, "price": 1, "thumbnail": 1, "sale_price": 1}))

            return format_response(200, category_found, "Store category retrieved successfully")
        except Exception as e:
            return format_response(500, {"general": [f"Error retrieving store category: {str(e)}"]}, "Internal Server Error")

    @validate_access("/store-categories", "update")
    @api_bp.arguments(BaseStoreCategorySchema)
    def patch(self, data: BaseStoreCategorySchema, category_id: str):
        """
        Actualiza una categoría de tienda.

        Args:
            category_id (str): ID de la categoría.

        Request Body:
            - name (str): Nombre de la categoría.

        Returns:
            JSON: Mensaje de éxito si se actualizó correctamente.
        """
        try:
            category_name = data.get("name")
            order = data.get("order")

            # Verificar existencia de la categoría
            category_found = mongo.db.categories.find_one({
                "_id": ObjectId(category_id),
                "_deleted": {"$ne": True}
            })
            if not category_found:
                return format_response(404, {"not-found": ["Category not found"]}, "Not Found")

            # Verificar duplicado de nombre (excluyendo la misma categoría)
            existing_same_name = mongo.db.categories.find_one({
                "name": category_name,
                "_id": {"$ne": ObjectId(category_id)},
                "_deleted": {"$ne": True}
            })
            if existing_same_name:
                return format_response(400, {"conflict": ["Category name already exists"]}, "Bad Request")

            # Realizar la actualización
            mongo.db.categories.update_one(
                {"_id": ObjectId(category_id)},
                {"$set": {"name": category_name, "order": order}}
            )

            return format_response(200, {"entity_id": category_id}, "Category updated successfully")

        except Exception as e:
            return format_response(500, {"general": [f"Error creating store category: {str(e)}"]}, "Internal Server Error")

@api_bp.route("/store-categories/<string:category_id>/assign")
class StoreCategoryAssign(MethodView):
    """
    Clase para manejar la asignación de productos a categorías de tiendas.
    """

    decorators = [jwt_required()]

    @validate_access("/store-categories", "update")
    @api_bp.arguments(StoreCategorySchema)
    def patch(self, data: StoreCategorySchema, category_id: str):
        """
        Asigna productos a una categoría en una tienda.

        Args:
            category_id (str): ID de la categoría.

        Request Body:
            - products (list): Lista de ObjectId de productos a agregar.

        Returns:
            JSON: Mensaje de éxito si se actualizó correctamente.
        """
        try:
            product_ids = [ObjectId(pid) for pid in data.get("products", [])]

            # Buscar la categoría
            category = mongo.db.categories.find_one({
                "_id": ObjectId(category_id),
                "_deleted": {"$ne": True}
            })

            if not category:
                return format_response(404, {"not-found": ["Category not found"]}, "Not Found")

            # Unir productos existentes con los nuevos (sin duplicados)
            current_products = set(category.get("products", []))
            updated_products = list(current_products.union(product_ids))

            # Actualizar la categoría con la nueva lista de productos
            mongo.db.categories.update_one(
                {"_id": ObjectId(category_id)},
                {"$set": {"products": updated_products}}
            )

            return format_response(
                200,
                {"description": "Products assigned to category successfully"},
                "Success"
            )

        except Exception as e:
            return format_response(
                500,
                {"error": [f"Error assigning products: {str(e)}"]},
                "Internal Server Error"
            )

@api_bp.route("/store-categories/<string:category_id>/unassign")
class StoreCategoryUnassign(MethodView):
    """
    Desasigna productos de una categoría.
    """

    decorators = [jwt_required()]

    @validate_access("/store-categories", "update")
    @api_bp.arguments(StoreCategorySchema)  # Este schema debe tener un campo `products: List[str]`
    def patch(self, data: StoreCategorySchema, category_id: str):
        """
        Elimina productos de una categoría existente.

        Args:
            category_id (str): ID de la categoría.

        Request Body:
            - products (list): Lista de ObjectId (como string) de productos a eliminar.

        Returns:
            JSON: Mensaje de éxito si se actualizó correctamente.
        """
        try:
            product_ids = [ObjectId(pid) for pid in data.get("products", [])]

            # Buscar la categoría directamente
            category = mongo.db.categories.find_one({
                "_id": ObjectId(category_id),
                "_deleted": {"$ne": True}
            })

            if not category:
                return format_response(404, {"not-found": ["Category not found"]}, "Not Found")

            current_products = set(category.get("products", []))
            updated_products = list(current_products - set(product_ids))

            # Actualizar categoría con los productos restantes
            mongo.db.categories.update_one(
                {"_id": ObjectId(category_id)},
                {"$set": {"products": updated_products}}
            )

            return format_response(200, {
                "description": "Products removed from category successfully"
            }, "Success")

        except Exception as e:
            return format_response(
                500,
                {"error": [f"Error unassigning products from category: {str(e)}"]},
                "Internal Server Error"
            )

@api_bp.route("/store-categories/catalogs/<string:store_id>")
class StoreCategoryByStore(MethodView):
    """
    Lista categorías con productos filtrados por los asignados al catálogo de una tienda,
    cuyo horario esté activo.
    """

    decorators = [jwt_required()]

    @validate_access("/store-categories/catalogs", "read")
    @api_bp.arguments(ListCategoryRequestSchema, location="query")
    def get(self, pagination_options: dict, store_id: str):
        try:
            # 1. Parámetros opcionales
            page = pagination_options.get("page")
            per_page = pagination_options.get("per_page")
            search = pagination_options.get("search")
            product_name = pagination_options.get("product_name")
            has_offer = pagination_options.get("has_offer")
            is_new = pagination_options.get("is_new")
            sort_by = pagination_options.get("sort_by") or "created_at"
            sort_order = pagination_options.get("sort_order") or SortOrder.DESC
            if isinstance(sort_order, str):
                try:
                    sort_order = SortOrder[sort_order.upper()]
                except KeyError:
                    sort_order = SortOrder.DESC
            sort_direction = sort_order.value

            # 2. Hora actual para verificar disponibilidad
            # Hora de Panamá (UTC-5); el día también se toma en hora local
            local_now = now().astimezone(get_tz(-5))
            current_day = local_now.strftime("%A")
            current_hour = local_now.hour * 60 + local_now.minute

            # 3. Pipeline para obtener categorías con productos activos
            pipeline = [
                {"$match": {"_id": ObjectId(store_id), "_deleted": {"$ne": True}, "enabled": True}},
                {"$unwind": "$catalogs"},
                {
                    "$match": {
                        "catalogs.availability": {
                            "$elemMatch": {
                                "day": current_day,
                                "start": {"$lte": current_hour},
                                "end": {"$gte": current_hour}
                            }
                        }
                    }
                },
                {"$unwind": "$catalogs.products"},
                {
                    "$lookup": {
                        "from": "products",
                        "localField": "catalogs.products",
                        "foreignField": "_id",
                        "as": "product"
                    }
                },
                {"$unwind": "$product"},
                *([{
                    "$match": {
                        "$and": [
                            *([{"product.is_new": is_new}] if is_new is not None else []),
                            *([{"product.has_offer": has_offer}] if has_offer is not None else []),
                            *([{"product.name": {"$regex": product_name, "$options": "i"}}] if product_name else [])
                        ]
                    }
                }] if any([is_new, has_offer, product_name]) else []),
                {
                    "$lookup": {
                        "from": "categories",
                        "let": {"productId": "$product._id"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$and": [
                                            {"$in": ["$$productId", "$products"]},
                                            {"$eq": ["$_deleted", False]}
                                        ]
                                    }
                                }
                            }
                        ],
                        "as": "category"
                    }
                },
                {"$unwind": "$category"},
                {
                    "$sort": {
                        "product.created_at": sort_direction
                    }
                },
                {
                    "$group": {
                        "_id": "$category._id",
                        "name": {"$first": "$category.name"},
                        "created_at": {"$first": "$category.created_at"},
                        "order": {"$first": "$category.order"},
                        "products": {
                            "$push": {
                                "_id": "$product._id",
                                "name": "$product.name",
                                "is_new": "$product.is_new",
                                "has_offer": "$product.has_offer",
                                "price": "$product.price",
                                "sale_price": "$product.sale_price",
                                "description": "$product.description",
                                "sides": "$product.sides",
                                "enabled": "$product.enabled",
                                "thumbnail": "$product.thumbnail"
                            }
                        }
                    }
                }
            ]

            categories = list(mongo.db.stores.aggregate(pipeline))

            # 4. Filtrado por nombre de categoría
            if search:
                categories = [cat for cat in categories if search.lower() in cat["name"].lower()]

            # 5. Ordenamiento dinámico por categoría
            categories.sort(key=lambda x: x.get(sort_by) or "", reverse=(sort_direction == -1))

            # 6. Paginación opcional
            if page and per_page:
                page = int(page)
                per_page = int(per_page)
                total_items = len(categories)
                total_pages = (total_items + per_page - 1) // per_page
                start = (page - 1) * per_page
                end = start + per_page
                paginated_items = categories[start:end]
                response = {
                    "items": paginated_items,
                    "total_items": total_items,
                    "total_pages": total_pages,
                    "current_page": page,
                    "per_page": per_page,
                }
            else:
                response = {
                    "items": categories,
                    "total_items": len(categories),
                }

            # 7. Respuesta
            return format_response(200, response, "Categories retrieved successfully")

        except Exception as e:
            return format_response(
                500,
                {"error": f"Error retrieving categories for store: {str(e)}"},
                "Internal Server Error"
            )

@api_bp.route("/store-categories/search")
class StoreCategoryBySearch(MethodView):
    """
    Lista los productos que hacen match con la búsqueda y sean válidos por catálogo.
    """

    decorators = [jwt_required()]

    @validate_access("/store-categories/search", "read")
    @api_bp.arguments(ListCategoryRequestSchema, location="query")
    def get(self, pagination_options: dict):
        try:
            search = pagination_options.get("product_name", "")
            page = pagination_options.get("page")
            per_page = pagination_options.get("per_page")
            sort_by = pagination_options.get("sort_by") or "product.created_at"
            sort_order = pagination_options.get("sort_order") or SortOrder.DESC

            if isinstance(sort_order, str):
                try:
                    sort_order = SortOrder[sort_order.upper()]
                except KeyError:
                    sort_order = SortOrder.DESC
            sort_direction = sort_order.value

            # Hora de Panamá (UTC-5); el día también se toma en hora local
            local_now = now().astimezone(get_tz(-5))
            current_day = local_now.strftime("%A")
            current_hour = local_now.hour * 60 + local_now.minute

            pipeline = [
                {"$unwind": "$catalogs"},
                {
                    "$match": {
                        "catalogs.availability": {
                            "$elemMatch": {
                                "day": current_day,
                                "start": {"$lte": current_hour},
                                "end": {"$gte": current_hour}
                            }
                        }
                    }
                },
                {"$unwind": "$catalogs.products"},
                {
                    "$lookup": {
                        "from": "products",
                        "localField": "catalogs.products",
                        "foreignField": "_id",
                        "as": "product"
                    }
                },
                {"$unwind": "$product"},
                {
                    "$match": {
                        "product.name": {"$regex": search, "$options": "i"}
                    }
                },
                {
                    "$sort": {
                        sort_by: sort_direction
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "store_id": "$_id",
                        "product_id": "$product._id",
                        "name": "$product.name",
                        "is_new": "$product.is_new",
                        "has_offer": "$product.has_offer",
                        "price": "$product.price",
                        "sale_price": "$product.sale_price",
                        "description": "$product.description",
                        "sides": "$product.sides",
                        "enabled": "$product.enabled",
                        "thumbnail": "$product.thumbnail",
                        "created_at": "$product.created_at"
                    }
                }
            ]

            results = list(mongo.db.stores.aggregate(pipeline))

            # Aplicar paginación manual si viene page y per_page
            if page and per_page:
                page = int(page)
                per_page = int(per_page)
                total_items = len(results)
                total_pages = (total_items + per_page - 1) // per_page
                start = (page - 1) * per_page
                end = start + per_page
                paginated = results[start:end]
                return format_response(200, {
                    "items": paginated,
                    "total_items": total_items,
                    "total_pages": total_pages,
                    "current_page": page,
                    "per_page": per_page
                }, "Search retrieved successfully")

            # Sin paginación, devolver todos los resultados
            return format_response(200, {
                "items": results,
                "total_items": len(results)
            }, "Search retrieved successfully")

        except Exception as e:
            return format_response(
                500,
                {"error": f"Error retrieving product search: {str(e)}"},
                "Internal Server Error"
            )
