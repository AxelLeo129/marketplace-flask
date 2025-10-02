from enum import Enum
from app.schemas.common import PagedListRequestSchema, PagedListResponseSchema
from marshmallow import Schema, fields

from app.utils.enums import SortOrder


class ExportSeparator(Enum):
    Comma = ","
    Tab = "\t"
    SemiColon = ";"


class AssetSchema(Schema):
    doc_id = fields.String(required=True)
    from_id = fields.String(required=True)
    to_id = fields.String(required=True)
    date_gen = fields.DateTime(required=True)
    total = fields.Float(required=True)
    subtotal = fields.Float(required=True)
    tax = fields.Float(required=True)
    from_name = fields.String()
    to_name = fields.String()


class PagedAssetsListRequestSchema(PagedListRequestSchema):
    date_from = fields.DateTime(format="iso", required=True)
    date_to = fields.DateTime(format="iso", required=True)
    from_id = fields.String()
    to_id = fields.String()
    search = fields.String()


class ExportAssetsListRequestSchema(Schema):
    date_from = fields.DateTime(format="iso", required=True)
    date_to = fields.DateTime(format="iso", required=True)
    from_id = fields.String()
    to_id = fields.String()
    subject = fields.String()
    sort_by = fields.Str()
    sort_order = fields.Enum(SortOrder)
    separator = fields.Enum(ExportSeparator, load_default=ExportSeparator.Comma)


class PagedAssetsListResponseSchema(PagedListResponseSchema):
    items = fields.List(fields.Nested(AssetSchema))
