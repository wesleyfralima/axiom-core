"""What is worth telling somebody whose app is closed.

One thing at a time: a notice interrupts, so there are few kinds, and each
belongs to one moment. ``NoticeKey`` names one by what it is about and when:
told once, and a task that moves to another hour is another notice. One task
may be told more than once before it starts (a day before, ten minutes before):
each is a notice, and all of them are shown as one, the last in the place of
the others.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from a_core import ValueObject
from a_core.exceptions import InvalidValueError

USUAL_LEADS: str = "10"
"""How long before its time a task is told, in minutes ("1440,10": a day
before and ten minutes before), unless told otherwise."""

LONGEST_LEAD: int = 7 * 24 * 60
"""A week, in minutes: the earliest a task can be told."""

MOST_LEADS: int = 5
"""How many times one task can be told before it starts."""

NOTHING: str = "none"
"""``notices`` when nothing is wanted (what is stored is never empty)."""


class NoticeKind(StrEnum):
    """What a notice is about, in the order they are listed."""

    TASK = "task"  # one with a time is about to start
    TIMER = "timer"  # it still runs at the end of the day it started in
    MORNING = "morning"  # the day begins: what it holds
    CLOSE = "close"  # the day ends: what is left of it


ALL_NOTICES: str = ",".join(NoticeKind)

_BEFORE: str = "~"
"""Between a key and how long before its task it is told."""


@dataclass(frozen=True, kw_only=True)
class NoticeKey(ValueObject):
    """Which notice it is.

    Attributes:
        kind (NoticeKind): What it is about.
        of (str): The task's ID, the timer's, or the day.
        at (datetime | None): When the task starts (an instant); None for
            the others.
        before (int | None): How many minutes before that it is told.
    """

    kind: NoticeKind
    of: str
    at: datetime | None = None
    before: int | None = None

    def __str__(self) -> str:
        """As it is kept, and read back by ``parse``."""
        at: str = f"@{self.at.isoformat()}" if self.at else ""
        before: str = "" if self.before is None else f"{_BEFORE}{self.before}"
        return f"{self.kind}:{self.of}{at}{before}"

    @classmethod
    def parse(cls, text: str) -> "NoticeKey":
        """The key a text says.

        Raises:
            InvalidValueError: If it is not one.
        """
        whole, _, before = text.partition(_BEFORE)
        kind, _, rest = whole.partition(":")
        of, _, at = rest.partition("@")
        try:
            return cls(
                kind=NoticeKind(kind),
                of=of,
                at=datetime.fromisoformat(at) if at else None,
                before=int(before) if before else None,
            )
        except ValueError as error:
            raise InvalidValueError(concept="notice", invalid_value=text) from error


def shown_as(key: str) -> str:
    """What a notice is shown as, from its key: the ones of a task before the
    same start are one on the screen, the last to come."""
    return key.partition(_BEFORE)[0]


def parse_leads(text: str) -> tuple[int, ...]:
    """How long before a task it is told, in minutes ("1440,10"), the longest
    first; 0 is at its time.

    Raises:
        InvalidValueError: If there is none, or too many, or one is not a
            number of minutes up to a week.
    """
    try:
        leads = {int(part) for part in text.split(",")}
    except ValueError:
        leads = set()
    if not 1 <= len(leads) <= MOST_LEADS or not all(
        0 <= lead <= LONGEST_LEAD for lead in leads
    ):
        raise InvalidValueError(
            concept=f"notice before (1 to {MOST_LEADS} times, in minutes, up to "
            f"{LONGEST_LEAD})",
            invalid_value=text,
        )
    return tuple(sorted(leads, reverse=True))


def leads_text(leads: tuple[int, ...]) -> str:
    """The leads as the preference keeps them."""
    return ",".join(str(lead) for lead in leads)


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
