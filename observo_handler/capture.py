"""
Error capture client for Observo.

Sends structured exception events to the Observo error-tracking endpoint
(``/api/v1/events/``), where they are fingerprinted and grouped into Issues.

Usage::

    from observo_handler import init_error_tracking, capture_exception

    init_error_tracking(
        project_id="your-project-id",
        api_key="your-api-key",
        observo_url="https://observo.example.com/api/v1/events/",
        environment="production",
        release="1.4.0",
    )

    try:
        risky()
    except Exception:
        capture_exception()   # ships the current exception, then re-raise if you want
"""
import os
import sys
import threading
import traceback

import requests

from .context import get_request_id, get_user_id

# Module-level config set by init_error_tracking().
_config = {
    'project_id': None,
    'api_key': None,
    'observo_url': None,
    'environment': None,
    'release': None,
    'timeout': 5,
}
_lock = threading.Lock()


def init_error_tracking(project_id, api_key, observo_url,
                        environment=None, release=None, timeout=5):
    """Configure the error capture client. Call once at startup."""
    with _lock:
        _config.update(
            project_id=project_id,
            api_key=api_key,
            observo_url=observo_url,
            environment=environment,
            release=release,
            timeout=timeout,
        )


def _is_in_app(filename):
    """Heuristic: frames under site-packages / stdlib are not 'in app'."""
    lowered = (filename or '').replace('\\', '/').lower()
    return 'site-packages' not in lowered and 'lib/python' not in lowered


def _build_frames(tb):
    """Turn a traceback into a list of structured frame dicts."""
    frames = []
    for frame, lineno in traceback.walk_tb(tb):
        code = frame.f_code
        filename = code.co_filename
        frames.append({
            'filename': os.path.basename(filename),
            'abs_path': filename,
            'module': frame.f_globals.get('__name__', ''),
            'function': code.co_name,
            'lineno': lineno,
            'in_app': _is_in_app(filename),
        })
    return frames


def capture_exception(exc=None, level='ERROR', tags=None, context=None):
    """
    Capture an exception and ship it to Observo.

    ``exc`` defaults to the exception currently being handled
    (``sys.exc_info()``). Never raises — capture failures are swallowed and
    written to stderr so they cannot crash the host application.
    """
    if exc is not None:
        exc_type, exc_value, tb = type(exc), exc, exc.__traceback__
    else:
        exc_type, exc_value, tb = sys.exc_info()

    if exc_type is None:
        return  # nothing to capture

    if not _config.get('observo_url'):
        return  # not configured

    try:
        payload = {
            'level': level,
            'message': str(exc_value) or exc_type.__name__,
            'exception_type': exc_type.__name__,
            'exception_value': str(exc_value),
            'stack_frames': _build_frames(tb),
            'stack_trace': ''.join(traceback.format_exception(exc_type, exc_value, tb)),
            'environment': _config.get('environment'),
            'release': _config.get('release'),
            'tags': tags or {},
            'context': context or {},
        }
        request_id = get_request_id()
        if request_id:
            payload['request_id'] = request_id
        user_id = get_user_id()
        if user_id:
            payload['user_id'] = str(user_id)

        requests.post(
            _config['observo_url'],
            json=payload,
            headers={
                'X-Project-ID': _config['project_id'],
                'Authorization': f"Bearer {_config['api_key']}",
                'Content-Type': 'application/json',
            },
            timeout=_config.get('timeout', 5),
        )
    except Exception as e:  # never let capture crash the caller
        sys.stderr.write(f"[observo] failed to capture exception: {e}\n")
