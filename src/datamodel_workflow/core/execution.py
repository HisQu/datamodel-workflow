"""Port for bounded execution of trusted offline functions."""

from collections.abc import Callable, Mapping
from typing import Protocol


class BoundedExecutor(Protocol):
    def __call__[T](
        self,
        function: Callable[..., T],
        args: tuple[object, ...],
        *,
        seconds: float,
        label: str,
        kwargs: Mapping[str, object] | None = None,
    ) -> T: ...
