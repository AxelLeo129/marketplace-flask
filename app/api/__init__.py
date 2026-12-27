from flask_smorest import Blueprint

api_bp = Blueprint("api", "api", url_prefix="/")

from . import users
from . import roles
from . import pages
from . import stores
from . import stores_catalogs
from . import store_categories
from . import products
from . import images
from . import banners
from . import coupons
from . import orders
from . import ratings
from . import notifications
from . import config
from . import dashboard
