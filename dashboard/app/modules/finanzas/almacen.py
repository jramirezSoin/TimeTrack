"""Persistencia en data/finanzas.json, compartida por Finanzas y Control de Gastos.

Formato: los campos planos de Finanzas (texto tal cual lo escribió el usuario) y una clave "control" con
{"ingresos": [...], "gastos": [...]}. Cada módulo reescribe solo lo suyo y conserva el resto del archivo.
"""
from __future__ import annotations

import json
from pathlib import Path

from timetrack.ledger import write_json_atomic

DEFAULT_PATH = Path(__file__).resolve().parents[4] / "data" / "finanzas.json"
CAMPOS = ("bruto", *(f"mes{i}" for i in range(1, 13)), "cantidad", "precio")
MAX_LARGO = 40
MAX_DESCRIPCION = 60
MAX_FILAS = 200


def _crudo(path: Path) -> dict:
    """Contenido completo del archivo; ausente, corrupto o con otra forma da {}."""
    try:
        datos = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def cargar(path: Path = DEFAULT_PATH) -> dict[str, str]:
    """Campos de Finanzas guardados (nunca rompe la página)."""
    datos = _crudo(path)
    return {k: v.strip()[:MAX_LARGO] for k, v in datos.items() if k in CAMPOS and isinstance(v, str) and v.strip()}


def guardar(valores: dict[str, str], path: Path = DEFAULT_PATH) -> None:
    """Reemplaza solo los campos de Finanzas; conserva "control" y cualquier otra clave."""
    resto = {k: v for k, v in _crudo(path).items() if k not in CAMPOS}
    limpio = {k: str(valores.get(k, "")).strip()[:MAX_LARGO] for k in CAMPOS}
    write_json_atomic(path, {**{k: v for k, v in limpio.items() if v}, **resto})


def _texto(x, largo: int) -> str:
    return x.strip()[:largo] if isinstance(x, str) else ""


def _ingreso(d) -> dict | None:
    if not isinstance(d, dict) or not _texto(d.get("id"), 20) or not _texto(d.get("descripcion"), 1):
        return None
    return {"id": _texto(d["id"], 20), "descripcion": _texto(d["descripcion"], MAX_DESCRIPCION),
            "monto": _texto(d.get("monto"), MAX_LARGO), "mes": _texto(d.get("mes"), 7),
            "recurrente": d.get("recurrente") is True}


def _gasto(d) -> dict | None:
    if not isinstance(d, dict) or not _texto(d.get("id"), 20) or not _texto(d.get("descripcion"), 1):
        return None
    meses = d.get("meses")
    meses = meses if isinstance(meses, int) and not isinstance(meses, bool) and 1 <= meses <= 120 else None
    return {"id": _texto(d["id"], 20), "descripcion": _texto(d["descripcion"], MAX_DESCRIPCION),
            "monto": _texto(d.get("monto"), MAX_LARGO), "desde": _texto(d.get("desde"), 7), "meses": meses}


def _lista(valor, limpiar) -> list[dict]:
    if not isinstance(valor, list):
        return []
    return [f for f in (limpiar(d) for d in valor[:MAX_FILAS]) if f]


def cargar_control(path: Path = DEFAULT_PATH) -> dict[str, list[dict]]:
    c = _crudo(path).get("control")
    c = c if isinstance(c, dict) else {}
    return {"ingresos": _lista(c.get("ingresos"), _ingreso), "gastos": _lista(c.get("gastos"), _gasto)}


def guardar_control(control: dict, path: Path = DEFAULT_PATH) -> None:
    """Reemplaza solo "control"; conserva los campos de Finanzas."""
    datos = _crudo(path)
    datos["control"] = {"ingresos": _lista(control.get("ingresos"), _ingreso),
                        "gastos": _lista(control.get("gastos"), _gasto)}
    write_json_atomic(path, datos)
