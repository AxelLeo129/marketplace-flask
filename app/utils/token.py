import secrets
from datetime import datetime, timedelta, timezone

def generate_verification_token():
    """
    Genera un token de verificación seguro y apto para URLs.

    Este método utiliza la biblioteca `secrets` para generar un token aleatorio
    que es seguro para ser utilizado en URLs. Es comúnmente empleado en procesos
    como la verificación de correos electrónicos o la recuperación de contraseñas.

    Returns:
        str: Un token seguro de 64 caracteres en formato apto para URLs.

    Ejemplo de uso:
        token = generate_verification_token()
        print(token)  # 'ZxK65rH-7f9KdTzEr_c5vTpyc8Y6Tf-X2LKP6Zs8VmU'
    """
    return secrets.token_urlsafe(64)  # Genera un token seguro y apto para URLs

def generate_token_with_expired():
    """
    Genera un token de verificación junto con una fecha de expiración.

    Este método crea un token seguro mediante `generate_verification_token()` y
    asigna una fecha de expiración para su validez. Es útil para sistemas que
    requieren tokens con un tiempo de vida limitado, como enlaces de activación
    de cuentas o restablecimiento de contraseñas.

    Returns:
        tuple: Una tupla con el token generado y su fecha de expiración:
            - token (str): El token de verificación.
            - expiracion (datetime): Fecha y hora de expiración (24 horas a partir de ahora, en UTC).

    Ejemplo de uso:
        token, expiracion = generate_token_with_expired()
        print(f"Token: {token}")
        print(f"Expira el: {expiracion}")

    Notas:
        - La fecha de expiración se calcula como 24 horas a partir del momento de la creación.
        - La hora de expiración está en formato UTC (`datetime.timezone.utc`).
    """
    token = generate_verification_token()  # Genera el token (por ejemplo, usando `secrets.token_urlsafe`)
    expiracion = datetime.now(timezone.utc) + timedelta(hours=24)  # Expira en 24 horas
    return token, expiracion
