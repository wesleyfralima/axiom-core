"""How a task stands, in a form that devices can merge in any order.

A task's status, its completion's moment and the time it took are one thing:
they travel and win together. And the last writer is the wrong rule for them:
a device that cancels a task without knowing it was done elsewhere must not
erase that it was done.

So each closing (done, cancelled, archived) is kept by its clock, and taking
one back (a reopen, an undo) names the closings it takes back — the ones that
device knew. Merging is a union, so the order of arrival never matters:

- a closing nobody took back stands; **done wins over cancelled**, whichever
  came later, then the later one;
- with none standing the task is open, as the last device to say how left it;
- a reopen or an undo never takes back a closing it did not know.

Versions before 0.46.0 sent each part as a field of its own, the last writer
winning. Among themselves those changes still go by that (every device already
did); against the ones made since, they merge as above — a device of an older
version cannot have known them.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Self

from a_core import ValueObject
from a_core.exceptions import ValidationException
from b_domain.value_objects.enums import TaskStatus
from b_domain.value_objects.sync import Hlc

STATUS: str = "status"
"""The field of a task's operation that carries a ``SyncStatus``."""

STATUS_PARTS: tuple[str, str, str] = (STATUS, "completed_at", "took_minutes")
"""What travels together in it."""

REOPENED: str = TaskStatus.REOPENED.value
"""What ``SyncStatus.overruled`` calls a task opened again."""


@dataclass(frozen=True, kw_only=True)
class Standing(ValueObject):
    """A status with what belongs to it, as the values travel (JSON).

    Attributes:
        status (str): The status.
        completed_at (str | None): When it was completed.
        took_minutes (int | None): The time it took, as the user told it.
    """

    status: str
    completed_at: str | None = None
    took_minutes: int | None = None

    @property
    def is_closed(self) -> bool:
        """Done, cancelled or archived."""
        return TaskStatus(self.status).is_closed

    @property
    def was_done(self) -> bool:
        """It was completed (and maybe archived after)."""
        return self.status == TaskStatus.DONE or (
            self.is_closed and self.completed_at is not None
        )

    def _whole(self) -> tuple[str, int]:
        """Which of two copies says more."""
        return self.completed_at or "", self.took_minutes or 0

    def _as_list(self) -> list[Any]:
        return [self.status, self.completed_at, self.took_minutes]


@dataclass(frozen=True, kw_only=True)
class SyncStatus(ValueObject):
    """What a device knows of how a task stands.

    Attributes:
        opened (Standing | None): The last open standing (None: only closings
            are known).
        opened_at (Hlc | None): Its clock.
        made (bool): It is the one the task was created with: any other
            wins over it (a next occurrence made again on another device
            does not undo what happened to it here).
        closings (Mapping[Hlc, Standing]): The closings standing.
        taken_back (frozenset[Hlc]): The closings a reopen or undo took back.
        apart_at (Hlc | None): The clock of the last status that came in
            parts (an older version's, or a row's first): it takes the place
            of the ones that came so before it.
    """

    opened: Standing | None = None
    opened_at: Hlc | None = None
    made: bool = False
    closings: Mapping[Hlc, Standing] = field(default_factory=dict)
    taken_back: frozenset[Hlc] = frozenset()
    apart_at: Hlc | None = None

    @classmethod
    def of(cls, standing: Standing, hlc: Hlc, made: bool = False) -> Self:
        """The status of a task known only by its fields: its standing, with
        the clock of its status (``made``: the one it was created with)."""
        if standing.is_closed:
            return cls(closings={hlc: standing}, apart_at=hlc)
        return cls(
            opened=standing,
            opened_at=hlc,
            made=made,
            # Made again, it takes the place of nothing
            apart_at=None if made else hlc,
        )

    @property
    def standing(self) -> Standing:
        """How the task stands.

        Raises:
            ValidationException: If nothing is known of it.
        """
        found: Hlc | None = self._standing_clock
        if found is None:
            raise ValidationException("Nothing is known of how the task stands.")
        return self.closings[found] if found in self.closings else self._open()

    @property
    def _standing_clock(self) -> Hlc | None:
        if self.closings:
            return max(self.closings, key=lambda c: (self.closings[c].was_done, c))
        return self.opened_at

    def _open(self) -> Standing:
        assert self.opened is not None
        return self.opened

    @property
    def latest(self) -> Hlc:
        """The latest clock in it."""
        clocks: list[Hlc] = [*self.closings, *self.taken_back]
        if self.opened_at is not None:
            clocks.append(self.opened_at)
        return max(clocks)

    def change(self, standing: Standing, hlc: Hlc) -> Self:
        """The task stands otherwise since ``hlc``, decided knowing all this:
        the closings that stood are taken back."""
        after: Self = replace(
            self, closings={}, taken_back=self.taken_back | set(self.closings)
        )
        if standing.is_closed:
            return replace(after, closings={hlc: standing})
        return replace(after, opened=standing, opened_at=hlc, made=False)

    def change_apart(
        self, values: Mapping[str, Any], clocks: Mapping[str, Hlc]
    ) -> Self:
        """Apply the parts as versions before 0.46.0 sent them, one by one.

        Args:
            values (Mapping[str, Any]): The parts that changed.
            clocks (Mapping[str, Hlc]): The clock of each.
        """
        now: Self = self
        if STATUS in values:
            if self.apart_at is not None and clocks[STATUS] <= self.apart_at:
                return self
            stood: Standing | None = self._apart()
            now = self.merge(
                self.of(
                    replace(stood, status=values[STATUS])
                    if stood
                    else Standing(status=values[STATUS]),
                    clocks[STATUS],
                )
            )
        at: Hlc | None = now.apart_at
        standing: Standing | None = now._apart()
        parts: dict[str, Any] = {
            name: value
            for name, value in values.items()
            if name != STATUS and at is not None and clocks[name] >= at
        }
        if at is None or standing is None or not parts:
            return now
        amended: Standing = replace(standing, **parts)
        if at in now.closings:
            return replace(now, closings={**now.closings, at: amended})
        return replace(now, opened=amended)

    def _apart(self) -> Standing | None:
        """The standing that came in parts, if it is still there."""
        if self.apart_at is None:
            return None
        if self.apart_at == self.opened_at:
            return self.opened
        return self.closings.get(self.apart_at)

    def merge(self, other: "SyncStatus") -> Self:
        """What both know."""
        apart: list[Hlc] = sorted(
            {c for c in (self.apart_at, other.apart_at) if c is not None}
        )
        # The later of the ones that came in parts takes the other's place
        taken_back: frozenset[Hlc] = (
            self.taken_back | other.taken_back | set(apart[:-1])
        )
        closings: dict[Hlc, Standing] = {}
        for clock, standing in (*self.closings.items(), *other.closings.items()):
            if clock not in taken_back:
                # The same closing, one of them still missing a part
                closings[clock] = max(
                    closings.get(clock, standing), standing, key=Standing._whole
                )
        mine_first: bool = other.opened_at is None or (
            self.opened_at is not None
            and (not self.made, self.opened_at) >= (not other.made, other.opened_at)
        )
        last: SyncStatus = self if mine_first else other
        return type(self)(
            opened=last.opened,
            opened_at=last.opened_at,
            made=last.made,
            closings=closings,
            taken_back=taken_back,
            apart_at=apart[-1] if apart else None,
        )

    def overruled(
        self, before: "SyncStatus", theirs: Iterable["SyncStatus"], device_id: str
    ) -> str | None:
        """What this device had made of the task that a merge did not keep.

        Only what was decided without knowing: a closing the other device
        took back, or a reopening it closed again, is no surprise.

        Args:
            before (SyncStatus): What the device knew; this one is what it
                knows after the merge.
            theirs (Iterable[SyncStatus]): What the other devices sent.
            device_id (str): This device, as in its clocks.

        Returns:
            str | None: The status it had closed the task with, ``"reopened"``
            when it had opened it again, or None: nothing was lost.
        """
        mine: Hlc | None = before._standing_clock
        now: Hlc | None = self._standing_clock
        if mine is None or now is None or mine.device_id != device_id or mine == now:
            return None
        was, stands = before.standing, self.standing
        if was.is_closed:
            lost: bool = (
                mine in self.closings
                and was.status != stands.status
                and not (was.was_done and stands.was_done)
            )
            return was.status if lost else None
        if (
            not before.taken_back
            or not stands.is_closed
            # Work going on is not a decision to open it again
            or was.status == TaskStatus.IN_PROGRESS
        ):
            return None
        knew: bool = any(
            now in t.closings
            and t.taken_back >= before.taken_back
            and t.opened_at is not None
            and t.opened_at >= mine
            for t in theirs
        )
        return None if knew else REOPENED

    def to_json(self) -> dict[str, Any]:
        """As JSON-ready data (``from_json`` reads it)."""
        return {
            "open": (
                [*self.opened._as_list(), str(self.opened_at), self.made]
                if self.opened is not None
                else None
            ),
            "closed": {
                str(clock): self.closings[clock]._as_list()
                for clock in sorted(self.closings)
            },
            "taken_back": [str(clock) for clock in sorted(self.taken_back)],
            "apart": str(self.apart_at) if self.apart_at else None,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Self:
        """Read what ``to_json`` wrote.

        Raises:
            ValidationException: If something is missing or malformed.
        """
        try:
            opened: list[Any] | None = data["open"]
            return cls(
                opened=_standing(opened[:3]) if opened else None,
                opened_at=Hlc.parse(opened[3]) if opened else None,
                made=bool(opened[4]) if opened else False,
                closings={
                    Hlc.parse(clock): _standing(values)
                    for clock, values in data["closed"].items()
                },
                taken_back=frozenset(Hlc.parse(c) for c in data["taken_back"]),
                apart_at=Hlc.parse(data["apart"]) if data["apart"] else None,
            )
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
            raise ValidationException(f"Not a task's status: {e}") from e


def _standing(values: list[Any]) -> Standing:
    status, completed_at, took_minutes = values
    return Standing(
        status=TaskStatus(status).value,
        completed_at=completed_at,
        took_minutes=took_minutes,
    )
