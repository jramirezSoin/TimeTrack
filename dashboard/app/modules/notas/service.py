"""Lógica de Notas (sin FastAPI): post-its con posición libre, persistidos en data/notas.json.

Formato: {"siguiente_id": N, "notas": [{"id", "texto", "color", "x", "y", "creada"}]}.
x e y son fracciones 0-1 del tablero, para que la nota quede en un sitio equivalente con cualquier tamaño de ventana.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path

from timetrack.ledger import write_json_atomic

DEFAULT_PATH = Path(__file__).resolve().parents[4] / "data" / "notas.json"
COLORES = ("grafito", "azul", "salvia", "ciruela", "ocre", "petroleo")
ETIQUETAS = {"grafito": "Grafito", "azul": "Azul tinta", "salvia": "Salvia", "ciruela": "Ciruela",
             "ocre": "Ocre", "petroleo": "Petróleo"}
MAX_TEXTO = 500
MAX_NOTAS = 200


class NotasError(Exception):
    """Error que se muestra tal cual al usuario."""


def _fraccion(v, defecto: float = 0.0) -> float:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return defecto
    if n != n:      # NaN
        return defecto
    return min(1.0, max(0.0, n))


def _nota(d) -> dict | None:
    """Una nota válida del archivo, o None si está mal formada."""
    if not isinstance(d, dict):
        return None
    id_, texto = d.get("id"), d.get("texto")
    if not isinstance(id_, int) or isinstance(id_, bool) or not isinstance(texto, str) or not texto.strip():
        return None
    color = d.get("color") if d.get("color") in COLORES else COLORES[0]
    return {"id": id_, "texto": texto.strip()[:MAX_TEXTO], "color": color,
            "x": _fraccion(d.get("x")), "y": _fraccion(d.get("y")),
            "creada": d["creada"] if isinstance(d.get("creada"), str) else ""}


def _posicion_inicial(id_: int) -> tuple[float, float]:
    """Cuadrícula de 4 columnas con un desfase fijo por id, para que las notas nuevas no se tapen del todo."""
    i = id_ - 1
    desfase = ((id_ * 7) % 5 - 2) * 0.012
    return (_fraccion(0.04 + (i % 4) * 0.25 + desfase), _fraccion(0.05 + ((i // 4) % 4) * 0.24 - desfase))


class NotasService:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else DEFAULT_PATH
        self._lock = threading.Lock()

    def _leer(self) -> tuple[int, list[dict]]:
        """Notas guardadas. Ausente da vacío; corrupto lanza NotasError (no se sobrescribe)."""
        try:
            crudo = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return 1, []
        except OSError as e:
            raise NotasError(f"No se pudo leer notas.json ({e.strerror or e}).") from e
        try:
            datos = json.loads(crudo)
            if not isinstance(datos, dict) or not isinstance(datos.get("notas"), list):
                raise ValueError("forma inesperada")
        except ValueError as e:
            raise NotasError("El archivo notas.json está corrupto; corríjalo o restáurelo a mano. No se modificó.") from e
        notas = [n for n in (_nota(d) for d in datos["notas"][:MAX_NOTAS]) if n]
        sig = datos.get("siguiente_id")
        sig = sig if isinstance(sig, int) and not isinstance(sig, bool) else 1
        return max([sig, *(n["id"] + 1 for n in notas)]), notas

    def _guardar(self, siguiente: int, notas: list[dict]) -> None:
        write_json_atomic(self.path, {"siguiente_id": siguiente, "notas": notas})

    def listar(self) -> list[dict]:
        with self._lock:
            return self._leer()[1]

    def crear(self, texto: str, color: str) -> dict:
        texto = (texto or "").strip()
        if not texto:
            raise NotasError("Escriba el texto de la nota.")
        if color not in COLORES:
            raise NotasError("Color inválido.")
        with self._lock:
            sig, notas = self._leer()
            if len(notas) >= MAX_NOTAS:
                raise NotasError(f"Hay demasiadas notas (máximo {MAX_NOTAS}); borre alguna.")
            x, y = _posicion_inicial(sig)
            nota = {"id": sig, "texto": texto[:MAX_TEXTO], "color": color, "x": x, "y": y,
                    "creada": datetime.now().replace(microsecond=0).isoformat()}
            self._guardar(sig + 1, [*notas, nota])
            return nota

    def _modificar(self, id_: int, cambio) -> None:
        with self._lock:
            sig, notas = self._leer()
            for n in notas:
                if n["id"] == id_:
                    cambio(n)
                    self._guardar(sig, notas)
                    return
            raise NotasError(f"No existe la nota {id_}.")

    def mover(self, id_: int, x, y) -> None:
        self._modificar(id_, lambda n: n.update(x=_fraccion(x, n["x"]), y=_fraccion(y, n["y"])))

    def cambiar_color(self, id_: int, color: str) -> None:
        if color not in COLORES:
            raise NotasError("Color inválido.")
        self._modificar(id_, lambda n: n.update(color=color))

    def borrar(self, id_: int) -> None:
        with self._lock:
            sig, notas = self._leer()
            if not any(n["id"] == id_ for n in notas):
                raise NotasError(f"No existe la nota {id_}.")
            self._guardar(sig, [n for n in notas if n["id"] != id_])
