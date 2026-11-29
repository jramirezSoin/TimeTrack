"""Control de gastos: proyección mensual pura (sin web, sin disco). Dinero en Decimal."""
from __future__ import annotations

import re
import secrets
from decimal import Decimal

from ..finanzas import calculo as fin

N_MESES = 12
_MES = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
NOMBRES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Set", "Oct", "Nov", "Dic"]


def indice(mes: str) -> int:
    """'2026-11' → número de mes absoluto (para comparar y restar meses)."""
    m = _MES.match(mes or "")
    if not m:
        raise ValueError(f"Mes inválido: «{mes}». Use el formato aaaa-mm.")
    return int(m.group(1)) * 12 + int(m.group(2)) - 1


def mes_de(i: int) -> str:
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def etiqueta(mes: str) -> str:
    return f"{NOMBRES[int(mes[5:7]) - 1]} {mes[2:4]}"


def salario_neto(valores_finanzas: dict) -> Decimal:
    """Salario neto mensual según Finanzas (0 si aún no hay bruto guardado)."""
    try:
        bruto = fin.dinero(valores_finanzas.get("bruto"), "El salario bruto")
    except ValueError:
        return Decimal(0)
    return fin.salario(bruto)["neto"]


def _monto(d: dict) -> Decimal:
    try:
        return fin.dinero(d.get("monto"))
    except ValueError:
        return Decimal(0)


def gasto_activo(g: dict, i: int) -> bool:
    try:
        d = indice(g["desde"])
    except ValueError:
        return False
    return d <= i and (g["meses"] is None or i < d + g["meses"])


def ingreso_activo(g: dict, i: int) -> bool:
    try:
        m = indice(g["mes"])
    except ValueError:
        return False
    return m <= i if g["recurrente"] else m == i


def proyeccion(neto: Decimal, ingresos: list[dict], gastos: list[dict], desde: str, n: int = N_MESES) -> list[dict]:
    filas, acumulado, base = [], Decimal(0), indice(desde)
    for i in range(base, base + n):
        ing = neto + sum((_monto(x) for x in ingresos if ingreso_activo(x, i)), Decimal(0))
        gas = sum((_monto(x) for x in gastos if gasto_activo(x, i)), Decimal(0))
        acumulado += ing - gas
        filas.append({"mes": mes_de(i), "ingresos": ing, "gastos": gas, "saldo": ing - gas, "acumulado": acumulado})
    return filas


def desglose(gastos: list[dict], mes: str) -> list[tuple[str, Decimal]]:
    """Gastos activos en `mes` por concepto, de mayor a menor."""
    i = indice(mes)
    return sorted(((g["descripcion"], _monto(g)) for g in gastos if gasto_activo(g, i)), key=lambda t: -t[1])


def restantes(g: dict, actual: str) -> int | None:
    """Cuotas que faltan desde `actual` (incluido); None si es fijo; 0 si ya terminó."""
    if g["meses"] is None:
        return None
    return max(0, indice(g["desde"]) + g["meses"] - max(indice(actual), indice(g["desde"])))


def _descripcion(f: dict) -> str:
    d = (f.get("descripcion") or "").strip()
    if not d:
        raise ValueError("Escriba una descripción.")
    if len(d) > 60:
        raise ValueError("La descripción admite 60 caracteres como máximo.")
    return d


def _monto_form(f: dict) -> str:
    m = fin.dinero(f.get("monto"), "El monto")
    if m <= 0:
        raise ValueError("El monto debe ser mayor que cero.")
    return str(fin._r(m))


def ingreso_desde_form(f: dict) -> dict:
    mes = (f.get("mes") or "").strip()
    indice(mes)
    return {"id": secrets.token_hex(4), "descripcion": _descripcion(f), "monto": _monto_form(f),
            "mes": mes, "recurrente": bool(f.get("recurrente"))}


def gasto_desde_form(f: dict) -> dict:
    desde = (f.get("desde") or "").strip()
    indice(desde)
    txt = (f.get("meses") or "").strip()
    meses = None
    if txt:
        if not txt.isdigit() or not 1 <= int(txt) <= 120:
            raise ValueError("La cantidad de meses debe ser un entero entre 1 y 120 (déjela vacía para un gasto fijo).")
        meses = int(txt)
    return {"id": secrets.token_hex(4), "descripcion": _descripcion(f), "monto": _monto_form(f),
            "desde": desde, "meses": meses}
