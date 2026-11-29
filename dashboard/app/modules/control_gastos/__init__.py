from pathlib import Path

from ...registry import Module
from . import router as _router

module = Module(
    name="gastos",
    title="Control de Gastos",
    description="Ingresos, gastos fijos y gastos a plazo proyectados a 12 meses.",
    router=_router.router,
    icon="bi-piggy-bank",
    grupo="personal",
    templates_dir=Path(__file__).parent / "templates",
)
