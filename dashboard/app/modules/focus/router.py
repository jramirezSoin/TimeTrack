"""Rutas del Focus Timer: solo sirve la página; el temporizador corre en el navegador (focus.js)."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return request.app.state.templates.TemplateResponse(request, "focus/index.html", {})
