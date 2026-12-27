
from abc import abstractmethod
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

T = TypeVar("T")


@dataclass
class BaseModel(Protocol, Generic[T]):
    @abstractmethod
    def encode(self) -> T: ...

    @classmethod
    @abstractmethod
    def decode(cls, v: T) -> "BaseModel": ...
