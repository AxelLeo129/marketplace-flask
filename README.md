## Contabot API

### Colaboradores
<table>
  <tr>
    <td align="center"><a style="color: black" href=""><img src="https://avatar-management--avatars.us-west-2.prod.public.atl-paas.net/6061da2200b79f0070ac9506/fbbbe30d-d168-46ec-844b-82adc38065f2/128" width="100" height="100" alt="Bryan Cruz"><br>Josue OTB</a></td>
    <td align="center"><a style="color: black" href="https://github.com/AxelLeo129"><img src="https://avatar-management--avatars.us-west-2.prod.public.atl-paas.net/712020:94df7b42-2a6b-40ac-ba0f-be8da19aaa92/7e46fdd0-8d69-487a-92f8-37bbe273e4ff/128" width="100" height="100" alt="Axel Leonardo"><br>Axel Leonardo</a></td>
    <td align="center"><a style="color: black" href=""><img src="https://avatar-management--avatars.us-west-2.prod.public.atl-paas.net/6061da230a6b3f006962dfc2/81abdea6-2c08-4c7d-85a6-07ca3b2d06e4/128" width="100" height="100" alt="Pablo Garcia"><br>Pablo García</a></td>
  </tr>
</table>

This is the API for the Contabot project.

### Setup and Installation

To set up and run this project locally, follow these steps:

1. **Install Poetry**: If you do not have Poetry installed, you can install it by following the instructions on the [Poetry website](https://python-poetry.org/docs/).

2. **Install Dependencies**: Run the following command to install the necessary dependencies:
   ```bash
   poetry install
   ```

3. **Activate the Virtual Environment**: To activate the Poetry-created virtual environment, you can use:
   ```bash
   poetry shell
   ```

4. **Run the Application**: Start the Flask application on port 8000 by setting the `FLASK_RUN_PORT` environment variable:
   ```bash
   FLASK_APP=app FLASK_RUN_PORT=8000 flask run
   ```

### Endpoints

- `/api/example` - GET - Returns a simple example message
