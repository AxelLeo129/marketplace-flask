from datetime import date, datetime

from bson import ObjectId
from marshmallow import ValidationError

from app.utils.datetime import get_tz

# Validador personalizado para ObjectId
def validate_object_id(value):
    try:
        ObjectId(value)  # Verifica si es un ObjectId válido
    except:
        raise ValidationError(f"{value} is not a valid ObjectId")

def json_serial(obj):
    """JSON serializer for objects not serializable by default json code"""

    if isinstance(obj, (datetime, date)):
        return obj.astimezone(get_tz(-5)).isoformat()
    raise TypeError("Type %s not serializable" % type(obj))
