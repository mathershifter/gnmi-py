import functools
import inspect
import warnings
from collections.abc import Callable
from typing import Any, TypeVar, cast

from gnmi._env import env
from gnmi.exceptions import GnmiDeprecationError

warnings.simplefilter("once", category=PendingDeprecationWarning)
warnings.simplefilter("once", category=DeprecationWarning)


T = TypeVar("T")


def deprecated(msg: str, cls: type[Warning] = DeprecationWarning) -> Callable[[T], T]:
    def decorator(target: T) -> T:
        if isinstance(target, type):
            orig_init = cast(
                Callable[..., Any], inspect.getattr_static(target, "__init__")
            )

            @functools.wraps(orig_init)
            def __init__(self: object, *args: Any, **kwargs: Any) -> None:
                if env.GNMIP_NO_DEPRECATED:
                    raise GnmiDeprecationError(msg)
                warnings.warn(msg, cls, stacklevel=2)
                orig_init(self, *args, **kwargs)

            type.__setattr__(target, "__init__", __init__)
            return target

        function = cast(Callable[..., Any], target)

        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            if env.GNMIP_NO_DEPRECATED:
                raise GnmiDeprecationError(msg)
            warnings.warn(msg, cls, stacklevel=2)
            return function(*args, **kwargs)

        return cast(T, wrapper)

    return decorator
