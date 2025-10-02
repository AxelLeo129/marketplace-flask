from datetime import datetime
from flask.views import MethodView
from flask_jwt_extended import jwt_required
from bson import ObjectId
from app import mongo
from app.utils.datetime import now
from app.utils.decorators import validate_access
from app.utils.enums import SortOrder
from app.utils.response import format_response
from app.schemas.coupons import CouponSchema, EditCouponSchema, ListCouponSchema
from app.utils.bson import oid_to_string
import re

from app.utils.utilities import convert_decimal_to_float
from . import api_bp

@api_bp.route("/coupons/validate/<string:code>")
class CouponValidate(MethodView):
    """
    Valida si un código de cupón es aplicable actualmente.
    """

    decorators = [jwt_required()]

    @validate_access("/coupons", "read")
    def get(self, code: str):
        try:            
            filter_criteria = {
              "_deleted": {"$ne": True},
              "enabled": True,
              "code": code.upper(),                
            }

            coupon = mongo.db.coupons.find_one(filter_criteria)
            if not coupon:
                    return format_response(404, {"error_code": "COUPON_NOT_FOUND", "not-fount": "Coupon not found" }, "Entity not found")

            current_date = datetime.utcnow()

            # 🔍 Validar si el cupón ha expirado
            if current_date < coupon["start_date"] or current_date > coupon["end_date"]:
                return format_response(400, { "error_code": "COUPON_EXPIRED", "error": "Coupon is expired or not yet valid"}, "Bad Request")           

            # 🔍 Validar si el cupón aún tiene usos disponibles
            if coupon["max_uses"] <= 0:
                return format_response(400, { "error_code": "COUPON_USAGE_LIMIT_REACHED", "error": "Coupon usage limit reached"}, "Bad Request")                        
           

            return format_response(200, oid_to_string(coupon), "Coupon is valid")

        except Exception as e:
            return format_response(500, {"error": [f"Error validating coupon: {str(e)}"]}, "Internal Server Error")

@api_bp.route("/coupons")
class Coupons(MethodView):
    """
    CRUD de cupones.
    """
    decorators = [jwt_required()]

    @validate_access("/coupons", "read")
    @api_bp.arguments(ListCouponSchema, location="query")
    def get(self, query_params: ListCouponSchema):
        """
        Lista cupones con paginación y búsqueda por código.
        """
        page = int(query_params.get("page", 1))
        per_page = int(query_params.get("per_page", 10))
        search: str = query_params.get("search")
        scope: str = query_params.get("scope")
        sort_by = query_params.get("sort_by") or "created_at"  # Default
        sort_order = query_params.get("sort_order") or SortOrder.DESC

        if isinstance(sort_order, str):
            try:
                sort_order = SortOrder[sort_order.upper()]
            except KeyError:
                sort_order = SortOrder.DESC

        sort_direction = sort_order.value

        filter = {"_deleted": {"$ne": True}}

        if scope:
            filter["scope"] = scope

        if search:
            regex_search = {"$regex": re.escape(search), "$options": "i"}
            filter["code"] = regex_search

        pipeline = [
            {"$match": filter},
            {"$sort": {sort_by: sort_direction}},
            {"$facet": {
                "totalData": [{"$skip": (page - 1) * per_page}, {"$limit": per_page}],
                "totalCount": [{"$count": "count"}]
            }},
        ]

        results = list(mongo.db.coupons.aggregate(pipeline))
        coupons = oid_to_string(results[0]["totalData"]) if results else []
        total_count = results[0]["totalCount"][0]["count"] if results[0]["totalCount"] else 0
        total_pages = (total_count + per_page - 1) // per_page

        return format_response(200, {
            "items": coupons,
            "total_items": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "per_page": per_page,
        }, "Coupons retrieved successfully")

    @validate_access("/coupons", "create")
    @api_bp.arguments(CouponSchema)
    def post(self, coupon_data: CouponSchema):
        """
        Crea un nuevo cupón validando código único.
        """
        if mongo.db.coupons.find_one({"code": coupon_data["code"], "_deleted": {"$ne": True}}):
            return format_response(400, {"error": ["Coupon code already exists"]}, "Bad Request")

        coupon_data = convert_decimal_to_float(coupon_data)
        coupon_data["created_at"] = coupon_data["updated_at"] = now()
        coupon_data["_deleted"] = False
        coupon_data["enabled"] = True
        result = mongo.db.coupons.insert_one(coupon_data)

        return format_response(201, {"entity_id": str(result.inserted_id)}, "Coupon created successfully")

@api_bp.route("/coupons/<string:coupon_id>")
class CouponDetail(MethodView):
    """
    Gestión de cupones por ID.
    """
    decorators = [jwt_required()]

    @validate_access("/coupons", "read")
    def get(self, coupon_id: str):
        """
        Recupera un cupón por su ID.
        """
        coupon = mongo.db.coupons.find_one({"_id": ObjectId(coupon_id), "_deleted": {"$ne": True}})
        if not coupon:
            return format_response(404, {"error": ["Coupon not found"]}, "Not Found")
        return format_response(200, oid_to_string(coupon), "Coupon retrieved successfully")

    @validate_access("/coupons", "update")
    @api_bp.arguments(EditCouponSchema)
    def patch(self, coupon_data: EditCouponSchema, coupon_id: str):
        """
        Actualiza un cupón.
        """
        coupon = mongo.db.coupons.find_one({"_id": ObjectId(coupon_id), "_deleted": {"$ne": True}})
        if not coupon:
            return format_response(404, {"error": ["Coupon not found"]}, "Not Found")

        coupon_data = convert_decimal_to_float(coupon_data)
        coupon_data["updated_at"] = now()
        mongo.db.coupons.update_one({"_id": ObjectId(coupon_id)}, {"$set": coupon_data})

        return format_response(200, {"message": "Coupon updated successfully"}, "Success")

    @validate_access("/coupons", "delete")
    def delete(self, coupon_id):
        """
        Eliminación lógica de un cupón.
        """
        result = mongo.db.coupons.update_one({"_id": ObjectId(coupon_id)}, {"$set": {"_deleted": True}})
        if result.modified_count == 0:
            return format_response(404, {"error": ["Coupon not found"]}, "Not Found")

        return format_response(200, {"message": "Coupon deleted successfully"}, "Success")
    
@api_bp.route("/coupons/active")
class ActiveCoupons(MethodView):
    """
    Recupera la lista de cupones activos y disponibles para su uso.
    """

    decorators = [jwt_required()]

    @validate_access("/coupons", "read")
    def get(self):
        """
        Retorna la lista de cupones activos.

        Returns:
            JSON: Lista de cupones disponibles según la fecha actual y disponibilidad.
        """
        try:
            today = datetime.utcnow()

            filter_criteria = {
                "_deleted": {"$ne": True},
                "start_date": {"$lte": today},
                "end_date": {"$gte": today},
                "scope": "global",
                "$or": [
                    {"max_uses": {"$gt": 0}},  # Cupones con usos disponibles
                    {"max_uses": None}  # Cupones sin límite de uso
                ]
            }

            coupons = list(mongo.db.coupons.find(filter_criteria).sort("created_at", -1))
            formatted_coupons = oid_to_string(coupons)

            return format_response(200, {"items": formatted_coupons}, "Active coupons retrieved successfully")

        except Exception as e:
            return format_response(500, {"error": [f"Error retrieving active coupons: {str(e)}"]}, "Internal Server Error")

