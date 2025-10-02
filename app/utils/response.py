from flask import jsonify

def format_response(code: int, result: dict, status: str):
    """
    Formatea una respuesta de error para mantener consistencia en toda la API.

    Args:
        code (int): Código de error HTTP.
        result (dict): Diccionario con detalles de la resolución.
        status (str): Descripción del estado HTTP.

    Returns:
        JSON: Respuesta formateada con `code`, (`errors` o `result`), y `status`.
    """
    response = {"code": code, "status": status}
    if code >= 400 and code < 600:
        response["errors"] = result
    else:
        response["result"] = result
    return jsonify(response), code
