from typing import Protocol

from gnmi.models.model import BaseModel


class Sinker[T: BaseModel](Protocol):
    def send(self, data: T) -> None: ...


# def render(data: BaseModel, sinker: Sinker) -> None:
#     sinker.send(data)
