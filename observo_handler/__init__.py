"""
Observo Logging Handler

Real-time log shipping + request correlation for Django and FastAPI apps.
"""

from .handler import ObservoHandler
from .middleware import RequestIDMiddleware
from .context import (
    ObservoContextFilter,
    bind_request_context,
    reset_request_context,
    get_request_id,
    get_user_id,
)
from .capture import init_error_tracking, capture_exception

__version__ = '1.2.0'
__all__ = [
    'ObservoHandler',
    'RequestIDMiddleware',
    'ObservoContextFilter',
    'bind_request_context',
    'reset_request_context',
    'get_request_id',
    'get_user_id',
    'init_error_tracking',
    'capture_exception',
]
