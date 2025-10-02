from marshmallow import Schema, fields


class EmailSchema(Schema):
    user = fields.Email(required=True)
    email = fields.Email(required=True)
    sent_by = fields.Email(required=True)
    received_on = fields.DateTime(format="iso", required=True)
    subject = fields.Str(required=True)
    contains_tax_assets = fields.Bool(required=True)
    body = fields.Str()


class SurveyedEmailSchema(EmailSchema):
    message_id = fields.String(required=True)
    created_at = fields.DateTime(required=True)


class ListEmailsSchema(Schema):
    emails = fields.List(fields.Nested(EmailSchema))
    total = fields.Integer()
