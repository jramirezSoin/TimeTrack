"""Rutas de Notas (HTMX). Los errores de usuario vuelven como fragmento con 200: htmx ignora los 4xx."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from .service import COLORES, ETIQUETAS, NotasError, NotasService

router = APIRouter()
service = NotasService()   # los tests lo reemplazan por uno con ruta temporal


def _tablero(request: Request, error: str | None = None) -> HTMLResponse:
    try:
        notas = service.listar()
    except NotasError as e:
        notas, error = [], error or str(e)
    return request.app.state.templates.TemplateResponse(
        request, "notas/_tablero.html", {"notas": notas, "colores": COLORES, "etiquetas": ETIQUETAS, "error": error})


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    try:
        notas, error = service.listar(), None
    except NotasError as e:
        notas, error = [], str(e)
    return request.app.state.templates.TemplateResponse(
        request, "notas/index.html", {"notas": notas, "colores": COLORES, "etiquetas": ETIQUETAS, "error": error})


@router.post("/nueva", response_class=HTMLResponse)
async def nueva(request: Request):
    f = await request.form()
    try:
        service.crear(str(f.get("texto", "")), str(f.get("color", COLORES[0])))
    except NotasError as e:
        return _tablero(request, str(e))
    return _tablero(request)


@router.post("/{nota_id}/mover")
async def mover(nota_id: int, request: Request):
    f = await request.form()
    try:
        service.mover(nota_id, f.get("x"), f.get("y"))
    except NotasError as e:
        return _tablero(request, str(e))
    return Response(status_code=204)


@router.post("/{nota_id}/color", response_class=HTMLResponse)
async def color(nota_id: int, request: Request):
    f = await request.form()
    try:
        service.cambiar_color(nota_id, str(f.get("color", "")))
    except NotasError as e:
        return _tablero(request, str(e))
    return _tablero(request)


@router.post("/{nota_id}/borrar", response_class=HTMLResponse)
def borrar(nota_id: int, request: Request):
    try:
        service.borrar(nota_id)
    except NotasError as e:
        return _tablero(request, str(e))
    return _tablero(request)
