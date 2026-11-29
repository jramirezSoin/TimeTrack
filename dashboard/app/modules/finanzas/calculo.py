"""Cálculos de Finanzas personales: puros (sin web, sin disco). Dinero en Decimal, redondeado a 2 decimales."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CCSS_TASA = Decimal("0.1083")   # cargas sociales del trabajador (10.83 %)
CENTAVOS = Decimal("0.01")
MAX_MONTO = Decimal("1e12")
RENTAS = { Decimal("4745000") : Decimal("0.25"), Decimal("2373000") : Decimal("0.20"), Decimal("1347000") : Decimal("0.15"), Decimal("918000") : Decimal("0.10") }

def _r(x: Decimal) -> Decimal:
    return x.quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def dinero(texto: str | None, campo: str = "El valor") -> Decimal:
    """Texto del formulario → Decimal. Vacío = 0; acepta coma o punto decimal; rechaza negativos y no numéricos."""
    t = (texto or "").strip().replace(" ", "").replace("₡", "")
    if not t:
        return Decimal(0)
    if "," in t and "." in t:             # «1,234.56»: la coma es separador de miles
        t = t.replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        v = Decimal(t)
    except InvalidOperation:
        raise ValueError(f"{campo} no es un número válido: «{texto.strip()}».") from None
    if not v.is_finite():
        raise ValueError(f"{campo} no es un número válido: «{texto.strip()}».")
    if v < 0:
        raise ValueError(f"{campo} no puede ser negativo.")
    if v > MAX_MONTO:
        raise ValueError(f"{campo} es demasiado grande.")
    return v

def pRenta(salario_bruto: Decimal) -> tuple[Decimal, Decimal]:
    for umbral, tasa in RENTAS.items():
        if salario_bruto > umbral:
            return umbral, tasa
    return (Decimal("0.0"), Decimal("0.0"))

def renta(salario_bruto: Decimal) -> Decimal:
    for umbral, tasa in RENTAS.items():
        if salario_bruto > umbral:
            return _r((salario_bruto - umbral) * tasa)
    return Decimal("0.0")


def neto(bruto: Decimal) -> dict:
    ccss = _r(bruto * CCSS_TASA)
    imp = _r(renta(bruto))
    tasa = pRenta(bruto)[1]
    return {"bruto": _r(bruto), "ccss": ccss, "renta": imp, "tasa": tasa, "neto": _r(bruto) - ccss - imp}


def salario(bruto: Decimal) -> dict:
    r = neto(bruto)
    r["quincenal"] = _r(r["neto"] / 2)
    return r


def aguinaldo(meses: list[Decimal]) -> dict:
    """Total = promedio de los 12 montos (los vacíos cuentan como 0)."""
    if len(meses) != 12:
        raise ValueError("El aguinaldo necesita exactamente 12 montos.")
    return {"total": _r(sum(meses, Decimal(0)) / 12)}


def extras(bruto: Decimal, cantidad: Decimal, precio: Decimal) -> dict:
    """Extras pagadas dobles: total = cantidad × precio × 2, se suma al bruto y luego se descuentan CCSS y renta."""
    total = _r(cantidad * precio * 2)
    r = neto(bruto + total)
    r["total_extras"] = total//2
    r["bruto_base"] = _r(bruto)
    return r
