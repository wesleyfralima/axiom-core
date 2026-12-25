"""Even a week out: what would move from its full days to the lighter ones.

A proposal: nothing is changed here. From each day with more than it holds,
the longest first, until it fits, each to the working day with the least on
it among those it fits in. Only what is free to move does: open, with no
time set, not late, not a hard deadline, not started, not a recurring one,
not a subtask. Never to today.
"""

from dataclasses import dataclass, field
from datetime import date

from a_core import DTO
from a_core.exceptions import ValidationException
from b_domain.entities import Task
from b_domain.ports.use_case import UseCase
from b_domain.value_objects import TaskStatus, UserId
from c_application.use_cases.task.agenda import (
    MAX_DAYS,
    Agenda,
    AgendaDay,
    agenda_from,
)
from c_application.use_cases.task.capacity import own_minutes
from c_application.use_cases.task.today import Day, collect_day


@dataclass(frozen=True, kw_only=True)
class EvenOutRequest(DTO):
    """So many days of one user, from ``start`` (None: today) on; those
    already gone are left alone."""

    user_id: str
    days: int = 7
    start: date | None = None


@dataclass(frozen=True, kw_only=True)
class EvenOutMoveDTO(DTO):
    """A task, and the day it would go to."""

    task_id: str
    title: str
    day: date


@dataclass(frozen=True, kw_only=True)
class EvenOutOutputDTO(DTO):
    """The moves, in order (none: nothing can move)."""

    moves: list[EvenOutMoveDTO] = field(default_factory=list)


class EvenOutUseCase(UseCase[EvenOutRequest, EvenOutOutputDTO]):
    """Propose the moves that make the days fit."""

    async def execute(self, request: EvenOutRequest) -> EvenOutOutputDTO:
        """Propose them.

        Raises:
            ValidationException: If the user ID is invalid, or the days are
                none or too many.
        """
        user_id: UserId = UserId.from_string(
            request.user_id, error_msg="Invalid user ID."
        )
        if not 1 <= request.days <= MAX_DAYS:
            raise ValidationException(f"An agenda has 1 to {MAX_DAYS} days.")
        moves: list[EvenOutMoveDTO] = []
        async with self.uow as uow:
            base: Day = await collect_day(uow, user_id, self.clock.now(), None)
            first: date = request.start or base.today
            ahead: int = (first - base.today).days + request.days
            if ahead < 1:
                return EvenOutOutputDTO()
            if ahead > MAX_DAYS:
                raise ValidationException(f"An agenda has 1 to {MAX_DAYS} days.")
            agenda: Agenda = await agenda_from(uow, user_id, base, ahead)
            days: list[AgendaDay] = [d for d in agenda.days if d.day >= first]
            for day in days:
                if day.day_off is not None or day.over <= 0:
                    continue
                free: list[tuple[int, Task]] = [
                    (await own_minutes(uow, t), t)
                    for t in day.tasks
                    if _can_move(t, agenda)
                ]
                for minutes, task in sorted(free, key=lambda f: -f[0]):
                    if day.over <= 0:
                        break
                    to: AgendaDay | None = min(
                        (
                            d
                            for d in days
                            if d is not day
                            and d.day != base.today
                            and d.is_business_day
                            and d.has_room_for(minutes)
                        ),
                        key=lambda d: d.planned,
                        default=None,
                    )
                    if to is None:
                        continue
                    day.planned -= minutes
                    to.planned += minutes
                    moves.append(
                        EvenOutMoveDTO(
                            task_id=str(task.id), title=str(task.title), day=to.day
                        )
                    )
        return EvenOutOutputDTO(moves=moves)


def _can_move(task: Task, agenda: Agenda) -> bool:
    """Whether a task is free to go to another day."""
    return (
        task not in agenda.base.overdue
        and not agenda.has_time(agenda.base.wall(task))
        and not task.strict_due
        and task.recurrence is None
        and task.parent_id is None
        and task.status != TaskStatus.IN_PROGRESS
    )
