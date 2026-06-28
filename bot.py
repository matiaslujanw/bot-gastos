"""Bot de Telegram para llevar el control de gastos.

Cargá gastos en lenguaje natural y elegí el rubro con botones.
Consultá tus gastos en lenguaje natural ("¿cuánto gasté en vicios?") o con comandos.
"""
import asyncio
import logging
import uuid
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

import db
from config import TELEGRAM_TOKEN, ALLOWED_USER_ID, RUBROS
from parser import interpretar
from periodos import resolver_periodo

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def _autorizado(update: Update) -> bool:
    if ALLOWED_USER_ID is None:
        return True
    return update.effective_user and update.effective_user.id == ALLOWED_USER_ID


def _fmt(monto: float) -> str:
    """Formatea un monto como $ 1.234,56 (estilo argentino)."""
    return "$ " + f"{monto:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


MES_ACTUAL = {"tipo": "mes_actual"}


# --- Respuestas reutilizables (las usan los comandos y las preguntas) ---

def texto_total(user_id: int, periodo: dict = MES_ACTUAL) -> str:
    desde, hasta, etiqueta = resolver_periodo(periodo)
    t = db.total_rango(desde, hasta, user_id)
    return f"📊 Gastaste {_fmt(t)} en {etiqueta}."


def texto_resumen(user_id: int, periodo: dict = MES_ACTUAL) -> str:
    desde, hasta, etiqueta = resolver_periodo(periodo)
    filas = db.total_por_rubro_rango(desde, hasta, user_id)
    if not filas:
        return f"No tenés gastos cargados en {etiqueta}."
    total = sum(t for _, t in filas)
    lineas = [f"📋 Resumen de {etiqueta}:\n"]
    for rubro, t in filas:
        pct = (t / total * 100) if total else 0
        lineas.append(f"• {rubro}: {_fmt(t)}  ({pct:.0f}%)")
    lineas.append(f"\n💰 Total: {_fmt(total)}")
    return "\n".join(lineas)


def texto_rubro(nombre: str, user_id: int, periodo: dict = MES_ACTUAL) -> str:
    desde, hasta, etiqueta = resolver_periodo(periodo)
    nombre = nombre.lower()
    t = db.total_de_rubro_rango(nombre, desde, hasta, user_id)
    return f"En «{nombre}» gastaste {_fmt(t)} en {etiqueta}."


def _guardar_y_confirmar(g, texto_orig, user_id) -> str:
    """Guarda un gasto y devuelve el texto de confirmación."""
    gid = db.agregar_gasto(
        monto=float(g["monto"]),
        rubro=g["rubro"].lower(),
        descripcion=g["descripcion"],
        texto_orig=texto_orig,
        user_id=user_id,
    )
    return (
        f"✅ {_fmt(g['monto'])} — {g['descripcion']} "
        f"[{g['rubro'].lower()}]  (id {gid})\n\n{texto_total(user_id)}"
    )


def _teclado_rubros(user_id, token, sugerido):
    """Arma los botones de rubros: existentes + sugeridos, con ⭐ en la sugerencia."""
    existentes = db.rubros_existentes(user_id)
    opciones = list(existentes)
    for r in RUBROS:
        if r not in opciones:
            opciones.append(r)
    if sugerido and sugerido not in opciones:
        opciones.insert(0, sugerido)

    botones = []
    fila = []
    for r in opciones:
        etiqueta = f"⭐ {r}" if r == sugerido else r
        fila.append(InlineKeyboardButton(etiqueta, callback_data=f"set|{token}|{r}"))
        if len(fila) == 2:
            botones.append(fila)
            fila = []
    if fila:
        botones.append(fila)
    botones.append([InlineKeyboardButton("✏️ Otro rubro", callback_data=f"otro|{token}")])
    botones.append([InlineKeyboardButton("❌ Cancelar", callback_data=f"cancel|{token}")])
    return InlineKeyboardMarkup(botones)


# --- Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    await update.message.reply_text(
        "¡Hola! Soy tu bot de gastos. 💸\n\n"
        "📝 Para cargar un gasto, contámelo:\n"
        "• «gasté 5000 en el súper»\n"
        "• «3 lucas en birra»\n"
        "Te voy a preguntar en qué rubro guardarlo. 👇\n\n"
        "❓ Para consultar, preguntame:\n"
        "• «¿cuánto gasté este mes?»\n"
        "• «¿cuánto llevo en vicios?»\n"
        "• «¿en qué gasté más?»\n\n"
        "Comandos: /total, /resumen, /rubro <nombre>, /ultimos, /borrar <id>, /ayuda"
    )


async def manejar_texto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return

    user_id = update.effective_user.id
    texto = update.message.text

    # ¿Estábamos esperando que escriba un rubro nuevo (botón "Otro")?
    token_pendiente = context.user_data.get("esperando_rubro")
    if token_pendiente:
        await _completar_rubro_manual(update, context, token_pendiente, texto)
        return

    try:
        res = await asyncio.to_thread(interpretar, texto)
    except Exception as e:
        logger.exception("Error interpretando mensaje")
        await update.message.reply_text(
            f"Uy, no pude interpretar eso 😕\n({e})\n"
            "Probá con «gasté 5000 en el súper» o «¿cuánto gasté este mes?»."
        )
        return

    if res["accion"] == "consultar":
        await _responder_consulta(update, res, user_id)
    else:
        await _pedir_rubros(update, context, res["gastos"], texto, user_id)


async def _responder_consulta(update, res, user_id):
    tipo = res.get("tipo", "total")
    periodo = res.get("periodo") or MES_ACTUAL
    if tipo == "por_rubro" and res.get("rubro"):
        await update.message.reply_text(texto_rubro(res["rubro"], user_id, periodo))
    elif tipo == "resumen":
        await update.message.reply_text(texto_resumen(user_id, periodo))
    else:
        await update.message.reply_text(texto_total(user_id, periodo))


async def _pedir_rubros(update, context, gastos, texto, user_id):
    """Por cada gasto detectado, pregunta el rubro con botones."""
    pendientes = context.user_data.setdefault("pendientes", {})
    for g in gastos:
        token = uuid.uuid4().hex[:8]
        sugerido = g.get("rubro", "otros").lower()
        pendientes[token] = {
            "monto": float(g["monto"]),
            "descripcion": g["descripcion"],
            "texto": texto,
        }
        await update.message.reply_text(
            f"💸 {_fmt(g['monto'])} — {g['descripcion']}\n¿En qué rubro lo guardo?",
            reply_markup=_teclado_rubros(user_id, token, sugerido),
        )


async def _completar_rubro_manual(update, context, token, rubro_texto):
    """El usuario escribió el nombre de un rubro nuevo tras tocar 'Otro'."""
    context.user_data.pop("esperando_rubro", None)
    pendientes = context.user_data.get("pendientes", {})
    pend = pendientes.pop(token, None)
    if not pend:
        await update.message.reply_text("Ese gasto ya no está pendiente. Cargalo de nuevo.")
        return
    g = {"monto": pend["monto"], "rubro": rubro_texto.strip().lower(),
         "descripcion": pend["descripcion"]}
    await update.message.reply_text(
        _guardar_y_confirmar(g, pend["texto"], update.effective_user.id)
    )


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not _autorizado(update):
        return

    accion, _, resto = query.data.partition("|")
    token, _, rubro = resto.partition("|")
    pendientes = context.user_data.get("pendientes", {})

    if accion == "cancel":
        pendientes.pop(token, None)
        await query.edit_message_text("❌ Gasto cancelado.")
        return

    if accion == "otro":
        if token not in pendientes:
            await query.edit_message_text("Ese gasto ya no está pendiente. Cargalo de nuevo.")
            return
        context.user_data["esperando_rubro"] = token
        await query.edit_message_text("✏️ Escribime el nombre del rubro:")
        return

    if accion == "set":
        pend = pendientes.pop(token, None)
        if not pend:
            await query.edit_message_text("Ese gasto ya no está pendiente. Cargalo de nuevo.")
            return
        g = {"monto": pend["monto"], "rubro": rubro, "descripcion": pend["descripcion"]}
        await query.edit_message_text(
            _guardar_y_confirmar(g, pend["texto"], update.effective_user.id)
        )


async def total(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    await update.message.reply_text(texto_total(update.effective_user.id))


async def resumen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    await update.message.reply_text(texto_resumen(update.effective_user.id))


async def rubro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    if not context.args:
        await update.message.reply_text("Usá: /rubro <nombre>  (ej: /rubro vicios)")
        return
    nombre = " ".join(context.args)
    await update.message.reply_text(texto_rubro(nombre, update.effective_user.id))


async def ultimos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    gastos = db.ultimos_gastos(update.effective_user.id)
    if not gastos:
        await update.message.reply_text("Todavía no cargaste ningún gasto.")
        return
    lineas = ["🧾 Últimos gastos:\n"]
    for g in gastos:
        fecha = datetime.fromisoformat(g["fecha"]).strftime("%d/%m")
        lineas.append(
            f"• id {g['id']} — {fecha} — {_fmt(g['monto'])} — "
            f"{g['descripcion']} [{g['rubro']}]"
        )
    await update.message.reply_text("\n".join(lineas))


async def borrar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Usá: /borrar <id>  (mirá los id con /ultimos)")
        return
    gid = int(context.args[0])
    if db.borrar_gasto(gid, update.effective_user.id):
        await update.message.reply_text(f"🗑️ Gasto {gid} borrado.")
    else:
        await update.message.reply_text(f"No encontré un gasto con id {gid}.")


def main():
    if not TELEGRAM_TOKEN:
        raise SystemExit("Falta TELEGRAM_TOKEN en el archivo .env")

    db.init_db()

    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler(["start", "ayuda", "help"], start))
    app.add_handler(CommandHandler("total", total))
    app.add_handler(CommandHandler("resumen", resumen))
    app.add_handler(CommandHandler("rubro", rubro))
    app.add_handler(CommandHandler("ultimos", ultimos))
    app.add_handler(CommandHandler("borrar", borrar))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, manejar_texto))

    logger.info("Bot iniciado. Esperando mensajes...")
    app.run_polling()


if __name__ == "__main__":
    main()
