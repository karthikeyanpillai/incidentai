from typing import Protocol

from pydantic import BaseModel


class Provider(Protocol):
    def generate[T: BaseModel](self, schema: type[T], context: dict) -> T: ...
