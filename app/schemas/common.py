from marshmallow import Schema, fields

from app.utils.enums import SortOrder


class PagedListRequestSchema(Schema):
    page = fields.Int(required=True)
    per_page = fields.Int(required=True)
    sort_by = fields.Str()
    sort_order = fields.Enum(SortOrder)


class PagedListResponseSchema(Schema):
    current_page = fields.Int(required=True)
    per_page = fields.Int(required=True)
    total_pages = fields.Int(required=True)
    total_items = fields.Int(required=True)
    items = fields.List(fields.Dict())


class SimpleResponseSchema(Schema):
    message = fields.Str(required=True)


class EntityCreatedResponseSchema(SimpleResponseSchema):
    entity_id = fields.Str(required=True)


class EntityDeletedResponseSchema(SimpleResponseSchema):
    entity_id = fields.Str(required=True)


class AuditableEntitySchema(Schema):
    _id = fields.String(required=True)
    created_at = fields.String(required=True)
    created_by = fields.String(required=True)
    updated_at = fields.String()
    updated_by = fields.String()
