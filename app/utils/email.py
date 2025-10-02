from sendgrid import SendGridAPIClient
from app.config import get_config
from app.utils.enums import EmailType

def send_email(email: str, subject: str, dinamic_content: dict[str, str], templateId: EmailType):
    """
    Envía un correo electrónico utilizando la API de SendGrid.

    Esta función utiliza la API de SendGrid para enviar correos electrónicos
    personalizados con plantillas dinámicas. Permite agregar contenido dinámico
    al cuerpo del correo y utiliza un identificador de plantilla (`templateId`)
    para formatear el mensaje.

    Args:
        email (str): Dirección de correo electrónico del destinatario.
        subject (str): Asunto del correo electrónico.
        dinamic_content (dict[str, str]): Diccionario con datos dinámicos para
            la plantilla del correo. Este diccionario debe incluir campos que
            coincidan con las variables definidas en la plantilla de SendGrid.
            - Ejemplo: {"name": "John Doe", "link": "https://example.com"}.
        templateId (EmailType): Identificador de la plantilla de SendGrid.
            Debe ser un valor de la enumeración `EmailType`.

    Returns:
        int: Código de estado HTTP devuelto por la API de SendGrid.
            - `202`: Indica que el correo se envió exitosamente.
            - `500`: Indica que ocurrió un error al intentar enviar el correo.

    Raises:
        Exception: Lanza una excepción si ocurre un error no controlado al
        interactuar con la API de SendGrid.

    Ejemplo de uso:
        ```python
        from app.utils.enums import EmailType

        send_email(
            email="user@example.com",
            subject="Recuperación de contraseña",
            dinamic_content={"name": "John Doe", "link": "https://example.com/reset-password"},
            templateId=EmailType.RECOVERY_PASSWORD
        )
        ```

    Notas:
        - El campo `subject` se agrega automáticamente al contenido dinámico.
        - La clave de API se obtiene desde la configuración (`get_config().SENGRID_API_KEY`).
        - La plantilla dinámica se especifica mediante `templateId` y debe
          corresponder a una plantilla válida definida en SendGrid.
        - Los errores se manejan devolviendo un código de estado `500` y
          registrando el mensaje de error en consola.

    """
    dinamic_content["subject"] = subject

    draft = {
        "personalizations": [
            {
                "to": [
                    {
                        "email": email
                    }
                ],
                "dynamic_template_data": dinamic_content
            }
        ],
        "from": {
            "email": "noreply-dev@yoibop.app"
        },
        "template_id": templateId.value
    }
    
    API_KEY = get_config().SENDGRID_API_KEY

    try:
        sg = SendGridAPIClient(api_key=API_KEY)
        result = sg.send(draft)
        return result.status_code
    except Exception as e:
        print(e)
        return 500