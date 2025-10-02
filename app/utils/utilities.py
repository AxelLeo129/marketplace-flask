import random
import string
from decimal import Decimal

def generar_string_aleatorio(longitud):
    """
    Genera un string aleatorio compuesto de letras (mayúsculas y minúsculas) y dígitos.

    Este método se utiliza para crear cadenas aleatorias de una longitud específica, 
    ideales para usos como contraseñas temporales, tokens de recuperación, u otros 
    propósitos similares donde se requiera un string único y seguro.

    Args:
        longitud (int): La longitud del string aleatorio que se desea generar.

    Returns:
        str: Un string aleatorio con la longitud especificada.

    Ejemplo de uso:
        ```python
        # Generar un string aleatorio de 8 caracteres
        string_aleatorio = generar_string_aleatorio(8)
        print(string_aleatorio)  # Ejemplo de salida: "aB3dE5Fg"
        ```

    Notas:
        - El string generado incluye letras del alfabeto (mayúsculas y minúsculas) 
          y dígitos del 0 al 9.
        - Se utiliza `random.choices()` para seleccionar caracteres aleatorios de 
          la combinación de `string.ascii_letters` y `string.digits`.
        - Asegúrate de que el valor de `longitud` sea un entero positivo para 
          evitar resultados inesperados.

    Raises:
        ValueError: Si `longitud` no es un entero positivo, el comportamiento del 
        método podría no ser válido (no está validado explícitamente en este código).

    """
    caracteres = string.ascii_letters + string.digits  # Letras mayúsculas, minúsculas y dígitos
    return ''.join(random.choices(caracteres, k=longitud))

def convert_decimal_to_float(data):
    """Recorre un diccionario y convierte todos los Decimals a float."""
    if isinstance(data, dict):
        return {k: convert_decimal_to_float(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [convert_decimal_to_float(item) for item in data]
    elif isinstance(data, Decimal):
        return float(data)
    return data
