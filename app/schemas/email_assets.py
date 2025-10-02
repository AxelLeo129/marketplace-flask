from app.schemas.assets import AssetSchema
from app.schemas.common import PagedListResponseSchema
from app.schemas.emails import SurveyedEmailSchema
from marshmallow import Schema, fields


class SurveyedEmailWithAssetsSchema(SurveyedEmailSchema):
    processed_assets = fields.List(fields.Nested(AssetSchema))


class FlatSurveyedEmailWithAssetSchema(SurveyedEmailWithAssetsSchema):
    processed_assets = fields.Nested(AssetSchema)


class FlatEmailAssetSchema(Schema):
    email = fields.String(required=True)
    surveyed_emails = fields.Nested(FlatSurveyedEmailWithAssetSchema, required=True)


class PagedFlatEmailAssetListResponseSchema(PagedListResponseSchema):
    items = fields.List(fields.Nested(FlatEmailAssetSchema))
