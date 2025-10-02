from enum import Enum

class SortOrder(Enum):
    """
    Enumeración para definir el orden de clasificación.

    Atributos:
        ASC (int): Orden ascendente.
        DESC (int): Orden descendente.
    """
    ASC = 1
    DESC = -1

class OnboardingStep(Enum):
    """
    Enumeración para los pasos del proceso de incorporación.

    Atributos:
        CONNECT_ACCOUNT (int): Paso para conectar la cuenta.
        BiRTH_DATE (int): Paso para ingresar la fecha de nacimiento.
        VERIFY_CONNECTION (int): Paso para verificar la conexión.
        CONFIRM_AND_FINALIZE (int): Paso para confirmar y finalizar el proceso.
    """
    CREATED_USER = 1
    EMAIL_VERIFIED = 2
    BIRTH_DATE = 3
    CONFIRM_AND_FINALIZE = 4

class OnboardingDirection(Enum):
    """
    Enumeración para las direcciones de navegación en el proceso de incorporación.

    Atributos:
        NEXT (str): Indica el siguiente paso.
        PREV (str): Indica el paso anterior.
    """
    NEXT = "next"
    PREV = "prev"

class EmailType(Enum):
    """
    Enumeración para los tipos de correos electrónicos enviados por el sistema.

    Esta clase define las plantillas dinámicas de SendGrid utilizadas para
    diferentes tipos de correos electrónicos. Cada valor representa el
    identificador único de una plantilla en SendGrid.

    Atributos:
        ACCOUNT_VERIFICATION (str): Plantilla para correos de verificación de cuenta.

    Uso:
        Esta clase se utiliza como argumento en funciones relacionadas con
        el envío de correos, asegurando que las plantillas utilizadas sean válidas.

    Ejemplo de uso:
        from app.utils.enums import EmailType

        # Utilizando una plantilla para enviar un correo
        send_email(
            email="user@example.com",
            subject="Verificación de cuenta",
            dinamic_content={"name": "John Doe"},
            templateId=EmailType.ACCOUNT_VERIFICATION
        )

    Notas:
        - Agregar nuevas plantillas requiere definir constantes adicionales en esta clase,
          siguiendo el formato `NOMBRE_PLANTILLA = "ID_PLANTILLA"`.
        - Los valores de la enumeración deben coincidir con los identificadores únicos
          de las plantillas definidas en SendGrid.
    """
    ACCOUNT_VERIFICATION = "d-aef4398db0d14cdda3800dbba4c9eee5"
    RECOVERY_PASSWORD = "d-57779a61746c4e3bbd67ce65ed57d891"
    RESEND_EMAIL_VERIFICAITON = "d-1ead391131784bb380350ba1ad1b80f2"
    VERIFICATION_CODE = "d-69f405b162154b29a2926a55ea1ccd05"
