from collections.abc import Callable
from typing import Any, TypeVar

_F = TypeVar("_F", bound=Callable[..., Any])

def configuration_option(*param_decls: str, **attrs: Any) -> Callable[[_F], _F]: ...
