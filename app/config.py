import os
from dotenv import load_dotenv

# Cargar .env solo en desarrollo
if os.getenv("ENV") != "PRODUCTION":
    load_dotenv(override=True)

# Permitir transporte inseguro (http) para OAuth2 solo en desarrollo
if os.getenv("ENV") != "PRODUCTION":
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

class Config:
    """
    Configuración base para la aplicación.
    Se usa como plantilla para los entornos de desarrollo y producción.
    """
    ENV = os.getenv("ENV", "DEVELOPMENT")
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"  # apagado salvo que se active explícitamente
    SECRET_KEY = os.getenv("SECRET_KEY")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

    # Configuración de MongoDB
    MONGO_USER = os.getenv("MONGO_USER")
    MONGO_PASS = os.getenv("MONGO_PASS")
    MONGO_HOST = os.getenv("MONGO_HOST")
    MONGO_DB = os.getenv("MONGO_DB")
    MONGO_URI_COMPLEMENT = os.getenv("MONGO_URI_COMPLEMENT", "?retryWrites=true&w=majority&appName=Cluster0")
    # MONGO_URI completo (ej. MongoDB local en Docker) tiene prioridad sobre las partes de Atlas
    MONGO_URI = os.getenv("MONGO_URI") or f"mongodb+srv://{MONGO_USER}:{MONGO_PASS}@{MONGO_HOST}/{MONGO_DB}{MONGO_URI_COMPLEMENT}"

    # Configuración de API
    API_TITLE = "SIT Marketplace API"
    API_VERSION = "v1"
    API_URL = os.getenv("API_URL")
    RESET_PASSWORD_URL = os.getenv("RESET_PASSWORD_URL")

    # Configuración de ObjectId's
    CUSTOMER_KEY = os.getenv("CUSTOMER_KEY") 

    # Configuración de Swagger y Redoc
    OPENAPI_VERSION = "3.0.3"
    OPENAPI_URL_PREFIX = "/"
    OPENAPI_SWAGGER_UI_PATH = "/docs"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.5/"
    OPENAPI_REDOC_PATH = "/redoc"
    OPENAPI_REDOC_UI_URL = "https://cdn.redoc.ly/redoc/latest/bundles/"

    # OAuth Config (Google)
    OAUTH_SCOPES = [
        "openid",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/userinfo.email",
    ]

    # Configuración de Email
    # EMAIL_BACKEND: "sendgrid" (servidor) o "mailpit" (local: los correos se ven en http://localhost:8025)
    EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "sendgrid")
    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
    EMAIL_FROM = os.getenv("EMAIL_FROM", "noreply-dev@yoibop.app")
    SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))

    # Configuración de AWS
    AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY")
    AWS_SECRET_KEY = os.getenv("AWS_SECRET_KEY")
    AWS_BUCKET_NAME = os.getenv("AWS_BUCKET_NAME")
    AWS_REGION = os.getenv("AWS_REGION", "us-east-2")

    # STORAGE_BACKEND: "s3" (servidor) o "local" (guarda en app/static/uploads y Flask las sirve)
    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "s3")

class Development(Config):
    """
    Configuración para entorno de desarrollo.
    """
    REDIRECT_OAUTH_URI = "http://localhost:3000"
    OAUTH_CLIENT_SECRET_FILE = "client_secret.json"
    OAUTH_CALLBACK_URI = "http://127.0.0.1:8000/auth/oauth2callback"

class Production(Config):
    """
    Configuración para entorno de producción en Digital Ocean.
    Se asume que el entorno se configura vía variables de entorno en Bitbucket Pipelines.
    """
    DEBUG = False
    REDIRECT_OAUTH_URI = os.getenv("REDIRECT_OAUTH_URI", "https://admin.conta.bot/onboarding")
    OAUTH_CLIENT_SECRET_FILE = os.getenv("OAUTH_CLIENT_SECRET_FILE")
    OAUTH_CALLBACK_URI = os.getenv("OAUTH_CALLBACK_URI")

def get_config():
    """
    Retorna la configuración apropiada según el entorno.
    Usa `Development` por defecto a menos que `ENV=PRODUCTION` esté definido.
    """
    return Production if os.getenv("ENV") == "PRODUCTION" else Development
