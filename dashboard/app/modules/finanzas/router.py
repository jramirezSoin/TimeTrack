"""Rutas de Finanzas (HTMX): una página con tres secciones y un único endpoint de cálculo."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from decimal import Decimal

from . import almacen, calculo as c

router = APIRouter()
RUTA = almacen.DEFAULT_PATH   # los tests lo reemplazan por un temporal

MESES = ["Diciembre", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
         "Julio", "Agosto", "Setiembre", "Octubre", "Noviembre"]


def colones(x) -> str:
    return f"₡{Decimal(x):,.2f}"


def render(request: Request, name: str, **ctx) -> HTMLResponse:
    request.app.state.templates.env.filters.setdefault("colones", colones)
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return render(request, "finanzas/index.html", meses=MESES, v=almacen.cargar(RUTA))


@router.post("/calcular", response_class=HTMLResponse)
async def calcular(request: Request):
    f = {k: str(v) for k, v in (await request.form()).items()}
    print(f"finanzas/calcular: {f}")
    try:
        bruto = c.dinero(f.get("bruto"), "El salario bruto")
        meses = [c.dinero(f.get(f"mes{i}"), f"El monto de {MESES[i - 1]}") for i in range(1, 13)]
        cantidad = c.dinero(f.get("cantidad"), "La cantidad de extras")
        precio = c.dinero(f.get("precio"), "El precio de las extras")
        ctx = {"salario": c.salario(bruto), "aguinaldo": c.aguinaldo(meses), "extras": c.extras(bruto, cantidad, precio)}
    except ValueError as e:   # entrada inválida: se muestra, no es un 500 (200 a propósito: htmx ignora los 4xx)
        return render(request, "finanzas/_resultados.html", error=str(e))
    try:                      # solo se guarda lo válido; si el disco falla se avisa pero el cálculo se muestra
        almacen.guardar(f, RUTA)
    except OSError as e:
        ctx["error"] = f"Se calculó, pero no se pudo guardar en finanzas.json: {e}"
    return render(request, "finanzas/_resultados.html", **ctx)
