# 📡 Bot de Telegram — Gestión UniFi

Bot de Telegram para administrar Access Points UniFi desde el celular. Permite ver el estado de la red, listar todos los APs con sus clientes conectados y reiniciar dispositivos de forma individual o masiva, todo desde una interfaz de botones inline.

Cada usuario autorizado se autentica con sus propias credenciales UniFi, manteniendo sesiones independientes contra el controlador.

---

## Funcionalidades

- **Estado de la red**: resumen de APs online/offline y total de clientes conectados
- **Listado de APs**: nombre, modelo, IP y cantidad de clientes por dispositivo
- **Reinicio individual**: seleccioná un AP específico con confirmación antes de ejecutar
- **Reinicio masivo**: reiniciá todos los APs a la vez, con doble confirmación
- **Multi-usuario**: cada usuario de Telegram usa sus propias credenciales UniFi
- **Sesiones independientes**: conectar/desconectar sin afectar a otros usuarios

---

## Requisitos

- Python 3.9 o superior
- Acceso de red al UniFi Controller (puerto 8443 por defecto)
- Usuario(s) creados en el UniFi Controller con permisos suficientes
- Token de un bot de Telegram (ver sección siguiente)

---

## Crear el bot en Telegram (paso a paso)

### 1. Hablar con BotFather

1. Abrí Telegram y buscá **@BotFather**
2. Iniciá una conversación con `/start`
3. Enviá el comando `/newbot`

### 2. Configurar el bot

BotFather te va a pedir dos cosas:

- **Nombre del bot**: el nombre visible, puede tener espacios. Ejemplo: `UniFi Manager`
- **Username del bot**: debe terminar en `bot`, sin espacios. Ejemplo: `unifi_manager_bot`

### 3. Guardar el token

Una vez creado, BotFather te responde con algo así:

```
Done! Congratulations on your new bot. You will find it at t.me/unifi_manager_bot.
You can now add a description, about section and profile picture for your bot, see /help for a list of commands.

Use this token to access the HTTP API:
1234567890:AABBccDDeeFFggHH-ejemplo_token_aqui

Keep your token secure and store it safely, it can be used by anyone to control your bot.
```

Copiá ese token. Lo vas a necesitar en el archivo `bot_unifi.py`.

> ⚠️ **Nunca subas el token a GitHub ni lo compartas.** Cualquiera con ese token puede controlar tu bot.

### 4. (Opcional) Configurar descripción e imagen

Podés personalizar el bot con:
- `/setdescription` — descripción que ve el usuario antes de iniciar
- `/setabouttext` — texto en el perfil del bot
- `/setuserpic` — foto de perfil

---

## Obtener tu Telegram ID

Para autorizar usuarios en el bot necesitás su **Telegram ID numérico** (no el @username).

1. Abrí Telegram y buscá **@userinfobot**
2. Enviá `/start`
3. Te responde con tu ID numérico. Ejemplo: `Your user-ID: 123456789`

Hacé esto con cada usuario que quieras autorizar.

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/bot-unifi-telegram.git
cd bot-unifi-telegram
```

### 2. Crear entorno virtual (recomendado)

```bash
python3 -m venv venv
source venv/bin/activate        # Linux / macOS
venv\Scripts\activate           # Windows
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

---

## Configuración

Abrí `bot_unifi.py` y editá la sección de configuración al inicio del archivo:

```python
# =============================================================================
# CONFIGURACION
# =============================================================================

BOT_TOKEN       = "TU_BOT_TOKEN_AQUI"   # Token que te dio BotFather
CONTROLLER_IP   = "192.168.1.1"          # IP de tu UniFi Controller
CONTROLLER_PORT = "8443"                  # Puerto del controlador (8443 por defecto)
SITE_NAME       = "default"               # Nombre del site en UniFi
```

Luego completá la sección de usuarios autorizados:

```python
ADMIN_USERS = {
    123456789: {                          # Telegram ID del usuario (número)
        "nombre":     "Juan",             # Nombre para mostrar en el bot
        "unifi_user": "juan_unifi",       # Usuario en el controlador UniFi
        "unifi_pass": "contrasena123",    # Contraseña en el controlador UniFi
    },
    987654321: {
        "nombre":     "Maria",
        "unifi_user": "maria_unifi",
        "unifi_pass": "PENDIENTE",        # "PENDIENTE" = el bot avisa que falta configurar
    },
}
```

> **Tip**: Si un usuario todavía no tiene contraseña configurada, dejá `"unifi_pass": "PENDIENTE"`. El bot le va a avisar que sus credenciales están incompletas.

---

## Ejecución

```bash
python bot_unifi.py
```

Si todo está bien, la terminal muestra:

```
INFO - Bot UniFi iniciado — sesiones independientes por usuario
```

Para dejarlo corriendo en background en Linux:

```bash
nohup python bot_unifi.py &
```

O con `screen`:

```bash
screen -S bot-unifi
python bot_unifi.py
# Ctrl+A, D para detachar
```

---

## Estructura del proyecto

```
bot-unifi-telegram/
├── bot_unifi.py       # Script principal del bot
├── requirements.txt   # Dependencias Python
├── .gitignore         # Excluye archivos sensibles
└── README.md          # Este archivo
```

---

## Dependencias

El archivo `requirements.txt` incluye:

```
python-telegram-bot==20.7
requests
urllib3
```

---

## Seguridad

- El bot solo responde a los Telegram IDs listados en `ADMIN_USERS`. Cualquier otro usuario recibe un mensaje de acceso denegado.
- Las credenciales UniFi **nunca salen del servidor** donde corre el bot; solo se usan para autenticarse contra el controlador.
- El controlador UniFi usa HTTPS con certificado autofirmado por defecto. El bot deshabilita la verificación SSL (`verify=False`) para poder conectarse. Si tu controlador tiene un certificado válido, podés cambiar eso a `verify=True`.
- **No subas `bot_unifi.py` con credenciales reales a GitHub.** Configurá las credenciales solo en el servidor donde corre el bot.

---

## Compatibilidad con UniFi Controller

Este bot usa la **API clásica** del UniFi Controller (endpoint `/api/login`), compatible con:

- UniFi Network Application 7.x y anteriores
- UniFi Controller self-hosted (Linux, Windows, Raspberry Pi)
- CloudKey Gen1/Gen2

> Para UniFi OS (Dream Machine, CloudKey Gen2 Plus con UniFi OS), el endpoint de login es diferente (`/api/auth/login`). En ese caso hay que adaptar la función `unifi_login()`.

---

## Licencia

MIT — libre para usar, modificar y distribuir.