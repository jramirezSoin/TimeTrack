"""Tipo de una tarea padre según el prefijo de su identificador.

SC200129882 -> Incidente (Bug en Azure), SS100001541 -> Solicitud de servicio (Bug),
HU217241 -> Historia de usuario (User Story). Un número sin prefijo (100001273) es un Incidente,
para no romper lo ya guardado.
"""
from __future__ import annotations

import re
from enum import Enum

_RE = re.compile(r"^(SC|SS|HU)?(\d+)$", re.IGNORECASE)
MENSAJE = "Identificador inválido: use SC, SS o HU seguido de números (p. ej. SS100001541)."


class Tipo(str, Enum):
    INCIDENTE = "incidente"
    SOLICITUD = "solicitud"
    HISTORIA = "historia"

    @property
    def etiqueta(self) -> str:
        return {"incidente": "Incidente", "solicitud": "Solicitud de servicio",
                "historia": "Historia de usuario"}[self.value]

    @property
    def work_item_type(self) -> str:
        """Tipo de work item que se crea en Azure."""
        return "User Story" if self is Tipo.HISTORIA else "Bug"


_POR_PREFIJO = {"SC": Tipo.INCIDENTE, "SS": Tipo.SOLICITUD, "HU": Tipo.HISTORIA}


def tipo_de(identificador: str) -> Tipo:
    """Tipo según el prefijo; sin prefijo es Incidente. ValueError si el formato no es válido."""
    m = _RE.match((identificador or "").strip())
    if not m:
        raise ValueError(MENSAJE)
    return _POR_PREFIJO.get((m.group(1) or "").upper(), Tipo.INCIDENTE)


def normalizar(identificador: str, estricto: bool = True) -> str:
    """Recorta y pone el prefijo en mayúsculas. Con `estricto=False` un formato desconocido se deja tal cual."""
    v = (identificador or "").strip()
    if _RE.match(v):
        return v.upper()
    if estricto:
        raise ValueError(MENSAJE)
    return v
