from pathlib import Path

from ...registry import Module
from . import router as _router

module = Module(
    name="focus",
    title="Focus Timer",
    description="Temporizador Pomodoro con pausas guiadas.",
    router=_router.router,
    icon="bi-stopwatch",
    grupo="personal",
    templates_dir=Path(__file__).parent / "templates",
)
