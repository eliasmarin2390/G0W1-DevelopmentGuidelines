"""Application port for typed direct-memory writes."""

from __future__ import annotations

from types import TracebackType
from typing import Protocol


class GameResourceWriter(Protocol):
    """Write typed values at offsets inside the current EE main RAM session."""

    def __enter__(self) -> GameResourceWriter: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def write_float32(self, address: int, value: float) -> None: ...

    def write_int32(self, address: int, value: int) -> None: ...
