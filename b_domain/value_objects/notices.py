"""What is worth telling somebody whose app is closed.

One thing at a time: a notice interrupts, so there are few kinds, and each
belongs to one moment. ``NoticeKey`` names one by what it is about and when:
told once, and a task that moves to another hour is another notice.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from a_core import ValueObject
from a_core.exceptions import InvalidValueError

TASK_NOTICE: timedelta = timedelta(minutes=10)
"""How long before its time a task is told."""

NOTHING: str = "none"
"""``notices`` when nothing is wanted (what is stored is never empty)."""


class NoticeKind(StrEnum):
    """What a notice is about, in the order they are listed."""

    TASK = "task"  # one with a time is about to start
    TIMER = "timer"  # it still runs at the end of the day it started in
    MORNING = "morning"  # the day begins: what it holds
    CLOSE = "close"  # the day ends: what is left of it


ALL_NOTICES: str = ",".join(NoticeKind)


@dataclass(frozen=True, kw_only=True)
class NoticeKey(ValueObject):
    """Which notice it is.

    Attributes:
        kind (NoticeKind): What it is about.
        of (str): The task's ID, the timer's, or the day.
        at (datetime | None): When the task starts (an instant); None for
            the others.
    """

    kind: NoticeKind
    of: str
    at: datetime | None = None

    def __str__(self) -> str:
        """As it is kept, and read back by ``parse``."""
        at: str = f"@{self.at.isoformat()}" if self.at else ""
        return f"{self.kind}:{self.of}{at}"

    @classmethod
    def parse(cls, text: str) -> "NoticeKey":
        """The key a text says.

        Raises:
            InvalidValueError: If it is not one.
        """
        kind, _, rest = text.partition(":")
        of, _, at = rest.partition("@")
        try:
            return cls(
                kind=NoticeKind(kind),
                of=of,
                at=datetime.fromisoformat(at) if at else None,
            )
        except ValueError as error:
            raise InvalidValueError(concept="notice", invalid_value=text) from error


def parse_notices(text: str) -> frozenset[NoticeKind]:
    """The kinds in a preference ("task,timer"; "none").

    Raises:
        InvalidValueError: If one of them is not a kind.
    """
    names: list[str] = [name.strip().lower() for name in text.split(",")]
    try:
        return frozenset(NoticeKind(n) for n in names if n and n != NOTHING)
    except ValueError as error:
        raise InvalidValueError(
            concept="notices", invalid_value=text, valid_options=[NOTHING, *NoticeKind]
        ) from error


def notices_text(kinds: frozenset[NoticeKind]) -> str:
    """The kinds as the preference keeps them, always in the same order."""
    return ",".join(k for k in NoticeKind if k in kinds) or NOTHING
