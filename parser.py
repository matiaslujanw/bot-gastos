"""Interpreta los mensajes vía OpenRouter.

Decide si el usuario quiere REGISTRAR un gasto o CONSULTAR sus gastos,
y devuelve la intención de forma estructurada.
"""
import json
from datetime import date

from openai import OpenAI

from config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
    RUBROS,
)

_client = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)

# Herramienta 1: registrar uno o más gastos.
_TOOL_REGISTRAR = {
    "type": "function",
    "function": {
        "name": "registrar_gastos",
        "description": (
            "Usar cuando el usuario CUENTA un gasto que hizo, para guardarlo. "
            "Un mensaje puede contener varios gastos."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "gastos": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "monto": {
                                "type": "number",
                                "description": "Monto del gasto en pesos (ej: '3 lucas' = 3000).",
                            },
                            "rubro": {
                                "type": "string",
                                "description": (
                                    "Categoría del gasto. Usá uno de los rubros sugeridos: "
                                    + ", ".join(RUBROS)
                                    + ". Si el usuario nombra un rubro explícito que no está en la lista, usalo igual."
                                ),
                            },
                            "descripcion": {
                                "type": "string",
                                "description": "Descripción breve de en qué se gastó (ej: 'súper', 'birra', 'nafta').",
                            },
                        },
                        "required": ["monto", "rubro", "descripcion"],
                    },
                }
            },
            "required": ["gastos"],
        },
    },
}

# Herramienta 2: consultar / preguntar sobre los gastos.
_TOOL_CONSULTAR = {
    "type": "function",
    "function": {
        "name": "consultar_gastos",
        "description": (
            "Usar cuando el usuario PREGUNTA algo sobre sus gastos "
            "(cuánto gastó, en qué rubro, resumen del mes, en qué gastó más)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tipo": {
                    "type": "string",
                    "enum": ["total", "por_rubro", "resumen"],
                    "description": (
                        "total = cuánto gastó en total. "
                        "por_rubro = cuánto gastó en un rubro puntual (requiere 'rubro'). "
                        "resumen = desglose por rubros, o 'en qué gasté más/menos'."
                    ),
                },
                "rubro": {
                    "type": "string",
                    "description": "El rubro consultado, solo cuando tipo=por_rubro (ej: 'vicios', 'comida').",
                },
                "periodo": {
                    "type": "object",
                    "description": "Período consultado. Si el usuario no menciona ninguno, usá tipo=mes_actual.",
                    "properties": {
                        "tipo": {
                            "type": "string",
                            "enum": [
                                "mes_actual", "mes_pasado", "semana_actual",
                                "semana_pasada", "anio_actual", "ultimos_n_dias",
                                "ultimos_n_meses", "mes_nombre", "todo",
                            ],
                        },
                        "n": {
                            "type": "integer",
                            "description": "Cantidad, para ultimos_n_dias o ultimos_n_meses (ej: 'últimos 3 meses' -> n=3).",
                        },
                        "mes": {
                            "type": "integer",
                            "description": "Número de mes 1-12, para mes_nombre (ej: 'en mayo' -> mes=5).",
                        },
                        "anio": {
                            "type": "integer",
                            "description": "Año, opcional, para mes_nombre (ej: 'marzo del año pasado').",
                        },
                    },
                    "required": ["tipo"],
                },
            },
            "required": ["tipo"],
        },
    },
}

def _system(hoy):
    return (
        "Sos un asistente de gastos personales en español rioplatense. "
        f"Hoy es {hoy.isoformat()}. "
        "El usuario puede (a) contarte un gasto para registrar, o (b) hacerte una pregunta sobre sus gastos. "
        "Si te CUENTA un gasto ('gasté 5000 en el súper', '3 lucas en birra'), usá registrar_gastos. "
        "Si te PREGUNTA algo ('cuánto gasté este mes', 'cuánto llevo en vicios en mayo', 'en qué gasté más'), "
        "usá consultar_gastos e identificá el período que menciona "
        "('este mes', 'en mayo', 'la semana pasada', 'los últimos 3 meses', 'este año'). "
        "Si no menciona período, usá periodo.tipo=mes_actual. "
        "Si el usuario indica explícitamente un rubro ('subilo a vicios', 'rubro fijos'), respetalo. "
        "Interpretá jerga argentina de plata: 'luca'=1000, 'X lucas'=X*1000, 'gamba'=100, 'palo'=1000000. "
        "Siempre respondé usando una de las dos herramientas."
    )


def interpretar(texto):
    """Devuelve la intención del mensaje como dict.

    - {"accion": "registrar", "gastos": [...]}
    - {"accion": "consultar", "tipo": "total|por_rubro|resumen", "rubro": str|None}

    Lanza ValueError si no se pudo interpretar.
    """
    resp = _client.chat.completions.create(
        model=OPENROUTER_MODEL,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": _system(date.today())},
            {"role": "user", "content": texto},
        ],
        tools=[_TOOL_REGISTRAR, _TOOL_CONSULTAR],
        tool_choice="required",
    )

    tool_calls = resp.choices[0].message.tool_calls
    if not tool_calls:
        raise ValueError("No entendí el mensaje.")

    call = tool_calls[0]
    args = json.loads(call.function.arguments)

    if call.function.name == "registrar_gastos":
        gastos = args.get("gastos", [])
        if not gastos:
            raise ValueError("No pude identificar ningún gasto en el mensaje.")
        return {"accion": "registrar", "gastos": gastos}

    # consultar_gastos
    return {
        "accion": "consultar",
        "tipo": args.get("tipo", "total"),
        "rubro": args.get("rubro"),
        "periodo": args.get("periodo") or {"tipo": "mes_actual"},
    }
