
from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol, TypeVar

T = TypeVar("T")


@dataclass
class BaseModel[T](Protocol):
    @abstractmethod
    def encode(self) -> T: ...

    @classmethod
    @abstractmethod
    def decode(cls, v: T) -> "BaseModel": ...
