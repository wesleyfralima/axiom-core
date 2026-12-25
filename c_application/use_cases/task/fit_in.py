"""Where a task with no time fits today: the first free time from now on.

A proposal: nothing is changed here. It starts at a quarter of an hour — the
next one, or the first after what is on the clock before it — and ends within
the productive day. What is on the clock is what the day shows there: the
open tasks with a time of their own, the occurrences to come, and those
already done.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta

from a_core import DTO
from b_domain.entities import Task
from b_domain.ports.use_case import UseCase
from b_domain.value_objects import UserId
from b_domain.value_objects.dates import start_of
from c_application.use_cases.task.agenda import Agenda, collect_agenda
from c_application.use_cases.task.capacity import here_minutes
from c_application.utils.task_utils import find_task

QUARTER: int = 15
"""The times proposed are this many minutes apart, on the hour."""


@dataclass(frozen=True, kw_only=True)
class FitInRequest(DTO):
    """One task of one user, by its ID or ID prefix."""

    user_id: str
    task_id_prefix: str


@dataclass(frozen=True, kw_only=True)
class FitInOutputDTO(DTO):
    """When it fits, as wall-clock time where the user is (None: nowhere)."""

    at: datetime | None


class FitInUseCase(UseCase[FitInRequest, FitInOutputDTO]):
    """Propose a time today for a task."""

    async def execute(self, request: FitInRequest) -> FitInOutputDTO:
        """Propose it.

        Raises:
            ValidationException: If the user ID or the prefix is invalid.
            EntityNotFound: If no task matches it.
            AmbiguousIdentifierError: If it matches several.
        """
        user_id: UserId = UserId.from_string(
            request.user_id, error_msg="Invalid user ID."
        )
        async with self.uow as uow:
            task: Task = await find_task(uow, request.task_id_prefix, user_id)
            agenda: Agenda = await collect_agenda(uow, user_id, self.clock.now(), 1)
            base = agenda.base
            taken: list[tuple[datetime, Task]] = [
                (wall, t)
                for wall, t in [
                    *((base.wall(t), t) for t in agenda.days[0].tasks),
                    *((base.wall(t), t) for t in base.done if t.due_date is not None),
                    *agenda.days[0].coming,
                ]
                if t.id != task.id
                and wall.date() == base.today
                and agenda.has_time(wall)
            ]
            # A parent takes only what its subtasks on other days do not
            busy: list[tuple[datetime, datetime]] = []
            for wall, t in taken:
                long: int = await here_minutes(uow, t)
                begins: datetime = start_of(wall, long, t.strict_due)
                busy.append((begins, begins + timedelta(minutes=long)))
            length = timedelta(minutes=await here_minutes(uow, task))

        opens: datetime = datetime.combine(
            base.today, time.fromisoformat(base.prefs.day_start)
        )
        ends: datetime = opens + timedelta(minutes=base.prefs.day_minutes)
        at: datetime = _quarter(max(base.wall_of(base.now), opens))
        for begins, over in sorted(busy):
            if over <= at:
                continue
            if begins - at >= length:
                break
            at = _quarter(over)
        return FitInOutputDTO(at=at if at + length <= ends else None)


def _quarter(moment: datetime) -> datetime:
    """The next quarter of an hour (the moment itself, when it is one)."""
    whole: datetime = moment.replace(second=0, microsecond=0)
    if whole < moment:
        whole += timedelta(minutes=1)
    return whole + timedelta(minutes=-whole.minute % QUARTER)
