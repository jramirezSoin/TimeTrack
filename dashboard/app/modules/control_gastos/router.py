"""Rutas de Control de Gastos (HTMX): cada cambio devuelve el panel completo ya recalculado."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from ...jobs import JobStore
from ..finanzas import almacen, router as fin_router
from . import agente, calculo as c, graficas

router = APIRouter()
jobs = JobStore()
TIPOS = ("ingresos", "gastos")


def _hoy() -> str:
    h = date.today()
    return f"{h.year:04d}-{h.month:02d}"


def _contexto(error: str | None = None, **extra) -> dict:
    ruta = fin_router.RUTA   # misma ruta de datos que Finanzas (los tests la reemplazan por un temporal)
    control = almacen.cargar_control(ruta)
    valores = almacen.cargar(ruta)
    hoy = _hoy()
    neto = c.salario_neto(valores)
    proy = c.proyeccion(neto, control["ingresos"], control["gastos"], hoy)
    return {
        "error": error, "hoy": hoy, "neto": neto, "tiene_salario": neto > 0, "control": control,
        "proy": proy, "actual": proy[0], "etiqueta": c.etiqueta,
        "restantes": lambda g: c.restantes(g, hoy),
        "g_mensual": graficas.barras_mensuales(proy),
        "g_linea": graficas.linea_acumulado(proy),
        "g_gastos": graficas.barras_gastos(c.desglose(control["gastos"], hoy)),
        "fi": {}, "fg": {}, **extra,
    }


def render(request: Request, name: str, **ctx) -> HTMLResponse:
    request.app.state.templates.env.filters.setdefault("colones", fin_router.colones)
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return render(request, "control_gastos/index.html", **_contexto())


async def _form(request: Request) -> dict:
    return {k: str(v) for k, v in (await request.form()).items()}


def _guardar(control: dict) -> str | None:
    try:
        almacen.guardar_control(control, fin_router.RUTA)
    except OSError as e:
        return f"No se pudo guardar en finanzas.json: {e}"
    return None


@router.post("/ingresos", response_class=HTMLResponse)
async def agregar_ingreso(request: Request):
    f = await _form(request)
    try:
        item = c.ingreso_desde_form(f)
    except ValueError as e:   # entrada inválida: se muestra, no es un 500 (200 a propósito: htmx ignora los 4xx)
        return render(request, "control_gastos/_panel.html", **_contexto(str(e), fi=f))
    control = almacen.cargar_control(fin_router.RUTA)
    control["ingresos"].append(item)
    return render(request, "control_gastos/_panel.html", **_contexto(_guardar(control)))


@router.post("/gastos", response_class=HTMLResponse)
async def agregar_gasto(request: Request):
    f = await _form(request)
    try:
        item = c.gasto_desde_form(f)
    except ValueError as e:
        return render(request, "control_gastos/_panel.html", **_contexto(str(e), fg=f))
    control = almacen.cargar_control(fin_router.RUTA)
    control["gastos"].append(item)
    return render(request, "control_gastos/_panel.html", **_contexto(_guardar(control)))


@router.post("/{tipo}/{item_id}/eliminar", response_class=HTMLResponse)
def eliminar(request: Request, tipo: str, item_id: str):
    if tipo not in TIPOS:
        raise HTTPException(status_code=404)
    control = almacen.cargar_control(fin_router.RUTA)
    control[tipo] = [x for x in control[tipo] if x["id"] != item_id]
    return render(request, "control_gastos/_panel.html", **_contexto(_guardar(control)))


# ───────────── agente de recomendaciones (solo se envía algo a la API al pulsar el botón) ─────────────
@router.post("/recomendaciones", response_class=HTMLResponse)
def pedir_recomendaciones(request: Request):
    ruta = fin_router.RUTA
    job = jobs.start("recomendaciones", lambda j: agente.generar_recomendaciones(ruta, progress=j.emit))
    return render(request, "control_gastos/_ia_job.html", job=job, log=job.snapshot())


@router.get("/recomendaciones/{job_id}", response_class=HTMLResponse)
def estado_recomendaciones(request: Request, job_id: str):
    job = jobs.get(job_id)
    if job is None:   # 200 a propósito: htmx no reemplaza el contenido con respuestas 4xx
        return render(request, "control_gastos/_ia_resultado.html", error="La tarea ya no existe. Pida las recomendaciones de nuevo.")
    log = job.snapshot()
    if job.status == "running":
        return render(request, "control_gastos/_ia_job.html", job=job, log=log)
    if job.status == "error":
        return render(request, "control_gastos/_ia_resultado.html", error=job.error, log=log)
    return render(request, "control_gastos/_ia_resultado.html", r=job.result, log=log)
