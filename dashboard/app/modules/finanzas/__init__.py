from pathlib import Path

from ...registry import Module
from . import router as _router

module = Module(
    name="finanzas",
    title="Finanzas",
    description="Salario neto, aguinaldo y salario con extras.",
    router=_router.router,
    icon="bi-wallet2",
    grupo="personal",
    templates_dir=Path(__file__).parent / "templates",
)
