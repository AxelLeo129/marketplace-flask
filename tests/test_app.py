"""Pruebas de arranque: la app carga y los schemas validan como se espera."""
import pytest
from marshmallow import ValidationError

from app.schemas.carts import CartItemSchema
from app.schemas.ratings import RatingSchema
from app.schemas.stores import MerchantByProductSchema

OBJECT_ID = "64b5f2f2d4f5a1a1a1a1a1b2"


def test_openapi_se_genera(client):
    """Generar el OpenAPI recorre todos los schemas: falla si alguno es inválido."""
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert len(response.get_json()["paths"]) > 50


@pytest.mark.parametrize("quantity", [0, -3])
def test_carrito_rechaza_cantidades_no_positivas(quantity):
    with pytest.raises(ValidationError):
        CartItemSchema().load({"product_id": OBJECT_ID, "quantity": quantity, "sides": []})


@pytest.mark.parametrize("rating", [0, 6, 9])
def test_rating_fuera_de_rango(rating):
    with pytest.raises(ValidationError) as error:
        RatingSchema().load({"rating": rating, "store_id": OBJECT_ID, "order_id": OBJECT_ID})

    assert "rating" in error.value.messages


def test_valores_por_defecto_de_busqueda():
    result = MerchantByProductSchema().load({"product_name": "kimchi", "lat": 14.6, "lng": -90.5})

    assert result["radius"] == 5000
    assert result["page"] == 1
