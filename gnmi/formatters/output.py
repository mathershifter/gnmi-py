from typing import Protocol, TypeVar

from gnmi.models.model import BaseModel

T = TypeVar("T", bound=BaseModel, contravariant=True)


class Sinker[T: BaseModel](Protocol):
    def send(self, data: T) -> None: ...


# def render(data: BaseModel, sinker: Sinker) -> None:
#     sinker.send(data)
