"""Convierte una descripción de período en un rango de fechas (desde, hasta).

`desde` es inclusive y `hasta` exclusive, ambos en formato 'YYYY-MM-DD'.
Devuelve también una etiqueta legible para mostrar (ej: 'mayo', 'esta semana').
"""
from datetime import date, timedelta

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def _iso(d: date) -> str:
    return d.isoformat()


def _primer_dia_mes(year, month):
    return date(year, month, 1)


def _sumar_meses(d: date, n: int) -> date:
    """Devuelve el primer día del mes resultante de sumar n meses a d."""
    total = (d.year * 12 + (d.month - 1)) + n
    year, month = divmod(total, 12)
    return date(year, month + 1, 1)


def resolver_periodo(periodo: dict, hoy: date = None):
    """periodo = {'tipo': str, 'n': int?, 'mes': int?, 'anio': int?}.

    Devuelve (desde_iso, hasta_iso, etiqueta).
    """
    hoy = hoy or date.today()
    tipo = (periodo or {}).get("tipo", "mes_actual")

    if tipo == "todo":
        return "0000-01-01", "9999-12-31", "en total"

    if tipo == "anio_actual":
        return (
            _iso(date(hoy.year, 1, 1)),
            _iso(date(hoy.year + 1, 1, 1)),
            f"{hoy.year}",
        )

    if tipo == "semana_actual":
        lunes = hoy - timedelta(days=hoy.weekday())
        return _iso(lunes), _iso(lunes + timedelta(days=7)), "esta semana"

    if tipo == "semana_pasada":
        lunes = hoy - timedelta(days=hoy.weekday() + 7)
        return _iso(lunes), _iso(lunes + timedelta(days=7)), "la semana pasada"

    if tipo == "mes_pasado":
        inicio = _sumar_meses(_primer_dia_mes(hoy.year, hoy.month), -1)
        fin = _primer_dia_mes(hoy.year, hoy.month)
        return _iso(inicio), _iso(fin), MESES[inicio.month - 1]

    if tipo == "ultimos_n_dias":
        n = int(periodo.get("n") or 7)
        desde = hoy - timedelta(days=n)
        return _iso(desde), _iso(hoy + timedelta(days=1)), f"los últimos {n} días"

    if tipo == "ultimos_n_meses":
        n = int(periodo.get("n") or 3)
        inicio = _sumar_meses(_primer_dia_mes(hoy.year, hoy.month), -(n - 1))
        fin = _sumar_meses(_primer_dia_mes(hoy.year, hoy.month), 1)
        return _iso(inicio), _iso(fin), f"los últimos {n} meses"

    if tipo == "mes_nombre":
        mes = int(periodo.get("mes") or hoy.month)
        anio = periodo.get("anio")
        if anio is None:
            # Si el mes pedido todavía no pasó este año, se refiere al año anterior.
            anio = hoy.year if mes <= hoy.month else hoy.year - 1
        anio = int(anio)
        inicio = _primer_dia_mes(anio, mes)
        fin = _sumar_meses(inicio, 1)
        etiqueta = MESES[mes - 1]
        if anio != hoy.year:
            etiqueta += f" {anio}"
        return _iso(inicio), _iso(fin), etiqueta

    # mes_actual (default)
    inicio = _primer_dia_mes(hoy.year, hoy.month)
    fin = _sumar_meses(inicio, 1)
    return _iso(inicio), _iso(fin), MESES[hoy.month - 1]
