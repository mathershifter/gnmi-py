
import sys
from importlib.metadata import version

__version__ = version("gnmi")

if sys.version_info < (3, 10):
    # see: https://devguide.python.org/devcycle/
    raise ValueError("Python 3.10+ is required")

from gnmi._env import env
from gnmi.api import capabilities, delete, get, replace, subscribe, update
from gnmi.async_session import AsyncSession
from gnmi.session import BasicAuth, Session
from gnmi.tls import TLSConfig, get_server_certificate

__all__ = [
    "AsyncSession",
    "BasicAuth",
    "Session",
    "TLSConfig",
    "capabilities",
    "delete",
    "env",
    "get",
    "get_server_certificate",
    "replace",
    "subscribe",
    "update",
]
