from bson import ObjectId


def oid_to_string(data):
    if isinstance(data, dict):
        return {k: oid_to_string(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [oid_to_string(item) for item in data]
    elif isinstance(data, ObjectId):
        return str(data)
    else:
        return data
