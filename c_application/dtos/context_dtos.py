from dataclasses import dataclass
from datetime import datetime

from a_core import DTO


@dataclass(frozen=True, kw_only=True)
class ContextOutputDTO(DTO):
    """A context as the interfaces see it.

    Attributes:
        id (str): The context's unique identifier.
        name (str): Human-readable name (e.g., "Work").
        icon (str): Emoji or symbol representing the context.
        created_at (datetime): When it was created: an order that a new one,
            or a new name, does not change.
        description (str): Optional descriptive text ("" when empty).
        is_active (bool): Whether it is the user's active context.
    """

    id: str
    name: str
    icon: str
    created_at: datetime
    description: str = ""
    is_active: bool = False
