# Pasos a seguir para el despliegue 
## (Bitbucket / DigitalOcean / GoDaddy)

### Habilitar Pipelines en Bitbucket
- Ingresar a `Menu Repositorio -> Pipelines -> Starter Pipeline`
- Continuamos con el botón Commit File. Esto creará un archivo llamado `bitbucket-pipelines.yml` en la raíz del proyecto para configurar el despligue.

### Autenticar Bitbucket con DigitalOcean
- Creamos un SSH ingresando a `Menu Repositorio -> Repository Settings-> Pipelines -> SSH Keys`
- Le damos click a Generate Keys
- Ingresamos al droplet y dentro de la terminal web hacemos lo siguiente:

```bash 
sudo nano ~/.ssh/authorized_keys
```
- Copiamos la public key que generamos en bitbucket y la pegamos en el archivo que abrimos en el droplet, guardamos el archivo.
- Damos permisos al folder y al archivo, reiniciamos el servicio:
```bash 
sudo chmod 700 ~/.ssh
sudo chmod 600 ~/.ssh/authorized_keys
sudo systemctl restart sshd
```
- Pegamos el IP del droplet en el input Host address y hacemos click en el botón Fetch, esto generará un fingerprint.
- Se habilitará el botón Add Host, clickeamos y esto agregará el registro a bitbucket.

### Configurar entornos
- En la siguiente dirección `Menu Repositorio -> Repository Settings-> Pipelines -> Deployments`
#### Variables de entorno
- Si necesitamos guardar variables globales para todos los entornos estos deben ir en la siguiente ruta `Menu Repositorio -> Repository Settings-> Pipelines -> Repository Variables`
- Se configuraron las variables:
    <table>
    <tr>
        <td><strong>SSH_USER</strong></td>
        <td>Nombre del usuario para la autenticación por SSH</td>
    </tr>
    <tr>
        <td><strong>SERVER_IP</strong></td>
        <td>IP del droplet</td>
    </tr>
    </table>

### Archivo bitbucket-pipelines.yml
- Agregamos la configuración que se encuentra en el archivo `bitbucket-pipelines.yml` dentro del mismo repositorio.

### Archivo deploy.sh
- Agregamos la configuración que se encuentra en el archivo `deploy.sh` dentro del mismo repositorio.

### Configuración en el servidor (Droplet):
- Ejecutamos los siguientes comandos en la terminal web para crear el entorno e instalar dependencias manualmente:
```bash 
mkdir -p /var/www/marketplace-api
cd /var/www/marketplace-api/
sudo apt update && sudo apt upgrade -y
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3.12-dev
python3.12 --version
pip --version
python3.12-pip
python3-pip
python3.12 -m ensurepip --default-pip
python3.12 -m pip --version
python3.12 -m pip install poetry
python3.12 -m pip install testresources
python3.12 -m pip install poetry
poetry env use python3.12
python3.12 -m pip list | grep six
python3.12 -m pip uninstall six -y
python3.12 -m pip install six
poetry env use python3.12
date
sudo timedatectl set-timezone UTC
sudo timedatectl set-ntp true
sudo apt update && sudo apt install --reinstall ca-certificates
sudo update-ca-certificates
python3.12 -m pip uninstall urllib3 requests -y
python3.12 -m pip install --no-cache-dir urllib3 requests
poetry install
```

### Configuración de Nginx:
- Ejecutamos los siguientes comandos en la terminal web del droplet:
```bash 
sudo nano /etc/nginx/sites-available/yoibop
```
- Pegamos el siguiente código:
```nginx
server {
    server_name yoibop.app www.yoibop.app;

    # Configuración para la API Flask
    location /api/ {
        proxy_pass http://127.0.0.1:5000/;  # Flask corre en el puerto 5000
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
- Seguimos ejecutando:
```bash 
sudo mkdir -p /etc/nginx/sites-available
sudo mkdir -p /etc/nginx/sites-enabled
sudo apt update
sudo apt install -y nginx
sudo nano /etc/nginx/sites-available/yoibop
sudo ln -s /etc/nginx/sites-available/yoibop /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```
### Ejecutamos el Pipeline:
- Hacemos push a la rama respectiva y así se ejecutaran los archivos respectivos para poner el proyecto en uso.


### Referencias:
 - [Entrega continua con Bitbucket pipelines, Digital Ocean y Laravel](https://dev.to/emmanuelbarturen/entrega-continua-con-bitbucket-pipelines-digital-ocean-y-laravel-55a2)
 - [godaddy digitalocean (Español](https://www.youtube.com/watch?v=hkvad89FKNA)