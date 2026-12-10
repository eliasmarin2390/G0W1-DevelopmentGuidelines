"""Generic domain model for action requests."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class ActionRequest:
    """Describe a generic action without transport or game-specific details.

    Action-specific parameter validation is intentionally deferred until the
    supported action capabilities have been verified. Origin and event
    metadata belong to the application layer, not this domain value object.
    The parameters mapping is a shallow read-only snapshot: its top-level
    entries cannot be changed through this instance, but mutable values are
    neither copied nor frozen.
    """

    action: str
    parameters: Mapping[str, object] = field(default_factory=dict)

    def __hash__(self) -> int:
        """Keep action requests intentionally unhashable."""
        raise TypeError("unhashable type: 'ActionRequest'")

    def __post_init__(self) -> None:
        """Validate required values and take a read-only parameter snapshot."""
        if not isinstance(self.action, str):
            raise TypeError("action must be a string")
        if not self.action or self.action != self.action.strip():
            raise ValueError("action must be non-empty without surrounding whitespace")

        if not isinstance(self.parameters, Mapping):
            raise TypeError("parameters must be a mapping")

        parameters = dict(self.parameters)
        for name in parameters:
            if not isinstance(name, str):
                raise TypeError("parameter names must be strings")
            if not name or name != name.strip():
                raise ValueError(
                    "parameter names must be non-empty without surrounding whitespace"
                )

        object.__setattr__(self, "parameters", MappingProxyType(parameters))
