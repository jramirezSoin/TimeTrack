from pathlib import Path

from ...registry import Module
from . import router as _router

module = Module(
    name="notas",
    title="Notas",
    description="Post-its libres que se guardan en notas.json.",
    router=_router.router,
    icon="bi-sticky",
    grupo="personal",
    templates_dir=Path(__file__).parent / "templates",
)
