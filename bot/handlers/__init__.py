from .start import router as start_router
from .chat import router as chat_router
from .callbacks import router as callback_router
from .admin_handler import router as admin_router
from .group_handler import router as group_router

all_routers = [
    start_router,
    admin_router,
    callback_router,
    group_router,
    chat_router,  # Must be last (catch-all)
]

__all__ = ["all_routers"]
