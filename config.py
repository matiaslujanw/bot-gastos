"""Configuración del bot: carga variables de entorno y constantes."""
import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Si está seteado, solo este usuario puede usar el bot.
_allowed = os.getenv("ALLOWED_USER_ID", "").strip()
ALLOWED_USER_ID = int(_allowed) if _allowed else None

# Endpoint de OpenRouter (compatible con la API de OpenAI).
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Modelo usado para interpretar los gastos. Configurable desde el .env.
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-haiku-4.5")

# Rubros sugeridos. Claude intenta encajar cada gasto en uno de estos,
# pero si vos nombrás otro explícitamente, lo respeta.
RUBROS = [
    "fijos",
    "comida",
    "transporte",
    "ocio",
    "vicios",
    "salud",
    "ropa",
    "hogar",
    "otros",
]

# Ubicación de la base de datos. En local usa un archivo en el proyecto;
# en Railway se apunta a un disco persistente vía la variable DB_PATH
# (ej: DB_PATH=/data/gastos.db) para que los gastos no se borren al redeploy.
DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "gastos.db"))
