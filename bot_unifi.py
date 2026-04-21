import requests
import time
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes
)
from requests.packages.urllib3.exceptions import InsecureRequestWarning

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

# =============================================================================
# CONFIGURACION
# =============================================================================
# Reemplaza los valores de ejemplo con los de tu entorno.

BOT_TOKEN       = "TU_BOT_TOKEN_AQUI"          # Token del bot de Telegram (ver README)
CONTROLLER_IP   = "192.168.1.1"                 # IP del servidor UniFi Controller
CONTROLLER_PORT = "8443"                         # Puerto del controlador (por defecto 8443)
SITE_NAME       = "default"                      # Nombre del site en UniFi (por defecto "default")

# =============================================================================
# USUARIOS AUTORIZADOS
# =============================================================================
# Solo los Telegram IDs listados aqui pueden usar el bot.
# Cada usuario tiene sus propias credenciales UniFi.
#
# Como obtener tu Telegram ID:
#   1. Habla con @userinfobot en Telegram
#   2. Te responde con tu User ID numerico
#
# Si el usuario aun no tiene contrasena, deja "unifi_pass" como "PENDIENTE".
# El bot le avisara que sus credenciales no estan configuradas.

ADMIN_USERS = {
    123456789: {                        # <-- Telegram ID del usuario 1
        "nombre":     "Nombre1",        # Nombre para mostrar en el bot
        "unifi_user": "usuario_unifi1", # Usuario en el controlador UniFi
        "unifi_pass": "PENDIENTE",      # Contrasena en el controlador UniFi
    },
    987654321: {                        # <-- Telegram ID del usuario 2
        "nombre":     "Nombre2",
        "unifi_user": "usuario_unifi2",
        "unifi_pass": "PENDIENTE",
    },
    # Agrega mas usuarios copiando el bloque anterior
}

# =============================================================================
# LOGGING
# =============================================================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# =============================================================================
# SESIONES INDEPENDIENTES POR USUARIO
# Cada usuario de Telegram tiene su propia sesion HTTP contra el controlador.
# {telegram_id: requests.Session o None}
# =============================================================================

unifi_sessions = {uid: None for uid in ADMIN_USERS}

# =============================================================================
# HELPERS DE USUARIO
# =============================================================================

def get_uid(update: Update) -> int:
    return update.effective_user.id if update.effective_user else None

def is_authorized(update: Update) -> bool:
    return get_uid(update) in ADMIN_USERS

def get_perfil(update: Update) -> dict:
    """Devuelve el dict de configuracion del usuario actual."""
    return ADMIN_USERS.get(get_uid(update), {})

def get_nombre(update: Update) -> str:
    return get_perfil(update).get("nombre", "Desconocido")

def tiene_pass(update: Update) -> bool:
    return get_perfil(update).get("unifi_pass", "PENDIENTE") != "PENDIENTE"

def get_session(update: Update):
    return unifi_sessions.get(get_uid(update))

def set_session(update: Update, session):
    unifi_sessions[get_uid(update)] = session

# =============================================================================
# UNIFI API
# =============================================================================

def unifi_login(update: Update):
    perfil  = get_perfil(update)
    u_user  = perfil["unifi_user"]
    u_pass  = perfil["unifi_pass"]

    session = requests.Session()
    url     = f"https://{CONTROLLER_IP}:{CONTROLLER_PORT}/api/login"
    resp    = session.post(
        url,
        json={"username": u_user, "password": u_pass},
        verify=False, timeout=10
    )
    if resp.status_code == 200:
        set_session(update, session)
        return session
    raise Exception(f"Login fallido (HTTP {resp.status_code}). Verificar credenciales.")

def unifi_logout(update: Update):
    session = get_session(update)
    if session:
        try:
            session.post(
                f"https://{CONTROLLER_IP}:{CONTROLLER_PORT}/api/logout",
                verify=False, timeout=5
            )
        except Exception:
            pass
        set_session(update, None)

def get_devices(update: Update):
    session = get_session(update)
    url     = f"https://{CONTROLLER_IP}:{CONTROLLER_PORT}/api/s/{SITE_NAME}/stat/device"
    resp    = session.get(url, verify=False, timeout=10)
    return resp.json().get("data", [])

def restart_ap(update: Update, mac: str) -> bool:
    session = get_session(update)
    url     = f"https://{CONTROLLER_IP}:{CONTROLLER_PORT}/api/s/{SITE_NAME}/cmd/devmgr"
    resp    = session.post(url, json={"cmd": "restart", "mac": mac}, verify=False, timeout=10)
    if resp.status_code == 200:
        return resp.json().get("meta", {}).get("rc") == "ok"
    return False

def estado_str(state) -> str:
    return "Online" if state == 1 else "Offline"

def estado_icon(state) -> str:
    return "🟢" if state == 1 else "🔴"

# =============================================================================
# TECLADOS
# =============================================================================

def kb_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Estado de la red",  callback_data="menu_estado")],
        [InlineKeyboardButton("📡 Ver todos los APs", callback_data="menu_aps")],
        [InlineKeyboardButton("🔄 Reiniciar AP(s)",   callback_data="menu_reiniciar")],
        [InlineKeyboardButton("🔌 Desconectar",       callback_data="menu_desconectar")],
    ])

def kb_volver():
    return InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Volver al menu", callback_data="volver_menu")]])

def kb_conectar():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔌 Conectar al controlador", callback_data="conectar")]])

# =============================================================================
# /start
# =============================================================================

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        await update.message.reply_text("⛔ No tenes permiso para usar este bot.")
        return

    nombre  = get_nombre(update)
    sesion  = get_session(update)
    perfil  = get_perfil(update)

    # Usuario sin contrasena configurada todavia
    if not tiene_pass(update):
        await update.message.reply_text(
            f"👋 Hola, *{nombre}*!\n\n"
            f"⚠️ Tus credenciales UniFi aun no estan configuradas.\n"
            f"Usuario asignado: `{perfil['unifi_user']}`\n\n"
            f"Pedile al administrador que cargue tu contrasena en el bot.",
            parse_mode="Markdown"
        )
        return

    if sesion:
        await update.message.reply_text(
            f"👋 Hola, *{nombre}*!\n"
            f"📡 *Bot de Gestion UniFi*\n"
            f"Estado: 🟢 *Conectado* (usuario: `{perfil['unifi_user']}`)\n\n"
            f"¿Que queres hacer?",
            parse_mode="Markdown",
            reply_markup=kb_menu()
        )
    else:
        await update.message.reply_text(
            f"👋 Hola, *{nombre}*!\n"
            f"📡 *Bot de Gestion UniFi*\n"
            f"Estado: 🔴 *Desconectado*\n"
            f"Usuario UniFi: `{perfil['unifi_user']}`\n\n"
            f"Presiona el boton para iniciar sesion en el controlador.",
            parse_mode="Markdown",
            reply_markup=kb_conectar()
        )

# =============================================================================
# CALLBACKS
# =============================================================================

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data   = query.data
    nombre = get_nombre(update)
    perfil = get_perfil(update)

    if not is_authorized(update):
        await query.edit_message_text("⛔ No tenes permiso.")
        return

    # Usuario sin contrasena
    if not tiene_pass(update) and data != "volver_menu":
        await query.edit_message_text(
            f"⚠️ *{nombre}*, tus credenciales UniFi aun no estan configuradas.\n"
            f"Pedile al administrador que cargue tu contrasena.",
            parse_mode="Markdown"
        )
        return

    # -------------------------------------------------------------------------
    # CONECTAR
    # -------------------------------------------------------------------------
    if data == "conectar":
        await query.edit_message_text(
            f"🔄 Conectando al controlador UniFi\n"
            f"Usuario: `{perfil['unifi_user']}`...",
            parse_mode="Markdown"
        )
        try:
            unifi_login(update)
            logger.info(f"Sesion UniFi iniciada por {nombre} ({perfil['unifi_user']})")
            await query.edit_message_text(
                f"✅ *Conectado exitosamente*\n"
                f"Bienvenido, *{nombre}* 👋\n"
                f"Usuario UniFi: `{perfil['unifi_user']}`\n\n"
                f"¿Que queres hacer?",
                parse_mode="Markdown",
                reply_markup=kb_menu()
            )
        except Exception as e:
            await query.edit_message_text(
                f"❌ No se pudo conectar:\n`{e}`",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Reintentar", callback_data="conectar")]
                ])
            )
        return

    # Verificar sesion activa para el resto de acciones
    if not get_session(update):
        await query.edit_message_text(
            "⚠️ Sesion cerrada. Conectate nuevamente.",
            reply_markup=kb_conectar()
        )
        return

    # -------------------------------------------------------------------------
    # VOLVER AL MENU
    # -------------------------------------------------------------------------
    if data == "volver_menu":
        await query.edit_message_text(
            f"📡 *Menu principal* — ¿Que queres hacer?",
            parse_mode="Markdown",
            reply_markup=kb_menu()
        )
        return

    # -------------------------------------------------------------------------
    # DESCONECTAR
    # -------------------------------------------------------------------------
    if data == "menu_desconectar":
        await query.edit_message_text(
            f"🔌 *{nombre}*, ¿confirmas la desconexion del controlador UniFi?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Si, desconectar", callback_data="desconectar_exec")],
                [InlineKeyboardButton("↩️ Cancelar",        callback_data="volver_menu")],
            ])
        )
        return

    if data == "desconectar_exec":
        unifi_logout(update)
        logger.info(f"Sesion UniFi cerrada por {nombre} ({perfil['unifi_user']})")
        await query.edit_message_text(
            f"🔌 *Desconectado del controlador UniFi.*\n"
            f"Usuario: `{perfil['unifi_user']}`\n\n"
            f"Podes volver a conectarte cuando quieras.",
            parse_mode="Markdown",
            reply_markup=kb_conectar()
        )
        return

    # -------------------------------------------------------------------------
    # ESTADO DE LA RED
    # -------------------------------------------------------------------------
    if data == "menu_estado":
        try:
            devices        = sorted(get_devices(update), key=lambda x: x.get("name", ""))
            online         = sum(1 for d in devices if d.get("state") == 1)
            offline        = len(devices) - online
            clientes_total = sum(d.get("num_sta", 0) for d in devices)

            await query.edit_message_text(
                f"📊 *Estado de la Red UniFi*\n"
                f"_(consultado por {nombre})_\n\n"
                f"🟢 APs Online:  *{online}*\n"
                f"🔴 APs Offline: *{offline}*\n"
                f"📡 Total APs:   *{len(devices)}*\n"
                f"👥 Clientes:    *{clientes_total}*",
                parse_mode="Markdown",
                reply_markup=kb_volver()
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Error: `{e}`", parse_mode="Markdown",
                                          reply_markup=kb_volver())
        return

    # -------------------------------------------------------------------------
    # LISTA DE APs
    # -------------------------------------------------------------------------
    if data == "menu_aps":
        try:
            devices = sorted(get_devices(update), key=lambda x: x.get("name", ""))
            if not devices:
                await query.edit_message_text("⚠️ No se encontraron dispositivos.",
                                              reply_markup=kb_volver())
                return

            lines = ["📡 *Access Points*\n"]
            for d in devices:
                lines.append(
                    f"{estado_icon(d.get('state'))} *{d.get('name','Sin nombre')}*\n"
                    f"   └ `{d.get('model','N/A')}` | IP: `{d.get('ip','N/A')}` | 👥 {d.get('num_sta',0)}"
                )

            await query.edit_message_text(
                "\n".join(lines),
                parse_mode="Markdown",
                reply_markup=kb_volver()
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Error: `{e}`", parse_mode="Markdown",
                                          reply_markup=kb_volver())
        return

    # -------------------------------------------------------------------------
    # MENU REINICIAR
    # -------------------------------------------------------------------------
    if data == "menu_reiniciar":
        try:
            devices = sorted(get_devices(update), key=lambda x: x.get("name", ""))
            context.bot_data[f"devices_{get_uid(update)}"] = devices

            keyboard = []
            for idx, d in enumerate(devices):
                label = f"{estado_icon(d.get('state'))} {d.get('name','Sin nombre')} ({d.get('num_sta',0)} clientes)"
                keyboard.append([InlineKeyboardButton(label, callback_data=f"restart_one_{idx}")])

            keyboard.append([InlineKeyboardButton("⚠️ REINICIAR TODOS", callback_data="restart_all_confirm")])
            keyboard.append([InlineKeyboardButton("↩️ Volver al menu",  callback_data="volver_menu")])

            await query.edit_message_text(
                "🔄 *Selecciona el AP a reiniciar:*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Error: `{e}`", parse_mode="Markdown",
                                          reply_markup=kb_volver())
        return

    # -------------------------------------------------------------------------
    # REINICIAR TODOS — confirmacion
    # -------------------------------------------------------------------------
    if data == "restart_all_confirm":
        devices = context.bot_data.get(f"devices_{get_uid(update)}", [])
        await query.edit_message_text(
            f"⚠️ *¿Estas seguro, {nombre}?*\n\n"
            f"Se reiniciaran *{len(devices)} APs*.\n"
            f"Todos los clientes perderan conexion temporalmente.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ SI, REINICIAR TODOS", callback_data="restart_all_execute")],
                [InlineKeyboardButton("↩️ Cancelar",            callback_data="menu_reiniciar")],
            ])
        )
        return

    # -------------------------------------------------------------------------
    # REINICIAR TODOS — ejecucion
    # -------------------------------------------------------------------------
    if data == "restart_all_execute":
        devices = context.bot_data.get(f"devices_{get_uid(update)}", [])
        await query.edit_message_text(f"🔄 {nombre} esta reiniciando {len(devices)} APs...")
        exitosos, fallidos = 0, 0
        try:
            for d in devices:
                mac  = d.get("mac")
                name = d.get("name", mac)
                if restart_ap(update, mac):
                    exitosos += 1
                    logger.info(f"Reiniciado: {name} (por {nombre})")
                else:
                    fallidos += 1
                    logger.warning(f"Fallo: {name} (por {nombre})")
                time.sleep(2)

            await query.edit_message_text(
                f"📊 *Reinicio masivo completado*\n"
                f"_(ejecutado por {nombre} con usuario `{perfil['unifi_user']}`)_\n\n"
                f"✅ Exitosos: *{exitosos}*\n"
                f"❌ Fallidos: *{fallidos}*\n"
                f"📡 Total:    *{len(devices)}*\n\n"
                f"ℹ️ Los APs tardan ~5-6 min en volver online.",
                parse_mode="Markdown",
                reply_markup=kb_volver()
            )
        except Exception as e:
            await query.edit_message_text(f"❌ Error: `{e}`", parse_mode="Markdown",
                                          reply_markup=kb_volver())
        return

    # -------------------------------------------------------------------------
    # REINICIAR AP INDIVIDUAL — confirmacion
    # -------------------------------------------------------------------------
    if data.startswith("restart_one_"):
        idx     = int(data.split("_")[-1])
        devices = context.bot_data.get(f"devices_{get_uid(update)}", [])
        d       = devices[idx]
        clientes = d.get("num_sta", 0)
        aviso    = f"\n⚠️ Hay *{clientes}* clientes que perderan conexion.\n" if clientes > 0 else "\n"

        await query.edit_message_text(
            f"📡 *AP Seleccionado*\n\n"
            f"Nombre: *{d.get('name','Sin nombre')}*\n"
            f"Modelo: `{d.get('model','N/A')}`\n"
            f"IP: `{d.get('ip','N/A')}`\n"
            f"MAC: `{d.get('mac')}`\n"
            f"Estado: {estado_icon(d.get('state'))} {estado_str(d.get('state'))}\n"
            f"Clientes: 👥 {clientes}"
            f"{aviso}"
            f"¿Confirmas el reinicio?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Si, reiniciar", callback_data=f"restart_exec_{idx}")],
                [InlineKeyboardButton("↩️ Volver",        callback_data="menu_reiniciar")],
            ])
        )
        return

    # -------------------------------------------------------------------------
    # REINICIAR AP INDIVIDUAL — ejecucion
    # -------------------------------------------------------------------------
    if data.startswith("restart_exec_"):
        idx     = int(data.split("_")[-1])
        devices = context.bot_data.get(f"devices_{get_uid(update)}", [])
        d       = devices[idx]
        nombre_ap = d.get("name", "Sin nombre")
        mac       = d.get("mac")

        await query.edit_message_text(
            f"🔄 {nombre} esta reiniciando *{nombre_ap}*...",
            parse_mode="Markdown"
        )
        try:
            ok = restart_ap(update, mac)
            if ok:
                texto = (
                    f"✅ Comando enviado a *{nombre_ap}*\n"
                    f"_(por {nombre} con usuario `{perfil['unifi_user']}`)_\n\n"
                    f"ℹ️ El AP tardara ~5-6 minutos en volver online."
                )
                logger.info(f"AP reiniciado: {nombre_ap} por {nombre} ({perfil['unifi_user']})")
            else:
                texto = f"❌ Error al enviar el comando a *{nombre_ap}*."

            await query.edit_message_text(texto, parse_mode="Markdown", reply_markup=kb_volver())
        except Exception as e:
            await query.edit_message_text(f"❌ Error: `{e}`", parse_mode="Markdown",
                                          reply_markup=kb_volver())
        return

# =============================================================================
# MAIN
# =============================================================================

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CallbackQueryHandler(callback_handler))

    logger.info("Bot UniFi iniciado — sesiones independientes por usuario")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()