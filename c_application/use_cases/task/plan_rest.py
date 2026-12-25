"""The end of the day's plan: where each task left goes, proposed.

``wrap`` says what can be done with each task left; this says what would be
done, for the user to take as it is or to change. Nothing is changed here.

- They go to **the next day the user works** (``plan_day``): tomorrow, but
  not a Saturday nor a holiday, unless they work on it.
- One with a time keeps it when it is free there, else takes the first free
  slot after it, else the first one of the day.
- One **put off again and again** (the radar's) goes first: the first free
  slot of the day.
- One with no time still has none.
- When the day is **full**, the next working day with room for it.
- One that has no place to go **stays** as it is: a habit whose next
  occurrence is that day, an hourly one, a subtask past its parent.

Late tasks from before today, when they are more than a few, are not
planned: thirty of them on tomorrow would be no plan. They are counted
(``late``), to be settled together.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from a_core import DTO
from b_domain.entities import Task
from b_domain.ports.use_case import UseCase
from b_domain.value_objects import TaskId, UserId
from c_application.dtos.task_dtos import TaskOutputDTO
from c_application.use_cases.task.agenda import (
    Agenda,
    AgendaDay,
    AgendaDayDTO,
    collect_agenda,
    day_output,
)
from c_application.use_cases.task.capacity import own_minutes
from c_application.use_cases.task.radar import RadarDTO, radar_of
from c_application.use_cases.task.today import Day
from c_application.use_cases.task.wrap import WrapAction, actions_of, fits_on

SLOT: int = 30
"""The minutes between the starts a free slot may have."""

LATE_PLANNED: int = 3
"""Up to how many late tasks from before today are planned one by one."""

# How far to look for a working day, and for one with room
_DAYS_AHEAD: int = 21


class PlanReason(StrEnum):
    """Why a task goes where it does."""

    SAME_TIME = "same_time"  # its own time is free there
    FREE_SLOT = "free_slot"  # its time is taken: the first free slot
    PUT_OFF = "put_off"  # put off, or missed, again and again: first thing
    ANY_TIME = "any_time"  # it has no time, or no slot is long enough
    DAY_FULL = "day_full"  # the plan's day is full: another one
    STAYS = "stays"  # nowhere to go


@dataclass(frozen=True, kw_only=True)
class PlanRestRequest(DTO):
    """The end of one user's day."""

    user_id: str


@dataclass(frozen=True, kw_only=True)
class PlannedTaskDTO(DTO):
    """A task left and the place proposed for it: ``day`` (None: it stays as
    it is) at ``at`` (None: no time set). ``actions``: what else can be done
    with it."""

    task: TaskOutputDTO
    day: date | None
    at: time | None
    reason: PlanReason
    actions: list[WrapAction]
    radar: RadarDTO | None = None


@dataclass(frozen=True, kw_only=True)
class PlanRestOutputDTO(DTO):
    """The plan. ``next_day`` is the plan's day as it is now, with nothing of
    today on it."""

    today: date
    now: datetime
    done_count: int
    left: list[PlannedTaskDTO] = field(default_factory=list)
    # Late from before today, too many to be planned one by one
    late: int = 0
    next_day: AgendaDayDTO


class PlanRestUseCase(UseCase[PlanRestRequest, PlanRestOutputDTO]):
    """Propose where each task left at the end of the day goes."""

    async def execute(self, request: PlanRestRequest) -> PlanRestOutputDTO:
        """Propose it.

        Raises:
            ValidationException: If the user ID is invalid.
        """
        user_id: UserId = UserId.from_string(
            request.user_id, error_msg="Invalid user ID."
        )
        async with self.uow as uow:
            agenda: Agenda = await collect_agenda(
                uow, user_id, self.clock.now(), _DAYS_AHEAD
            )
            base: Day = agenda.base
            pending: list[Task] = base.overdue + base.due_today
            old: list[Task] = [
                t for t in base.overdue if base.wall(t).date() < base.today
            ]
            late: int = len(old) if len(old) > LATE_PLANNED else 0
            if late:
                pending = [t for t in pending if t not in old]
            asked: set[TaskId] = {t.id for t in pending}
            # A subtask due with its parent goes with it
            pending = [
                t
                for t in pending
                if not (base.due_with_parent(t) and t.parent_id in asked)
            ]
            flagged: dict[TaskId, RadarDTO] = await radar_of(
                uow, user_id, base.prefs, pending, base.today, base.zone
            )

            target: AgendaDay = _next_working_day(agenda)
            next_day: AgendaDayDTO = await day_output(uow, agenda, target)
            planner = _Planner(agenda, target)
            places: dict[TaskId, _Place] = {}
            # Who chooses first: those put off, then by their time
            for task in sorted(pending, key=lambda t: t.id not in flagged):
                places[task.id] = planner.place(
                    task, await own_minutes(uow, task), first=task.id in flagged
                )
            return PlanRestOutputDTO(
                today=base.today,
                now=base.wall_of(base.now),
                done_count=len(base.done),
                left=[
                    PlannedTaskDTO(
                        task=await base.shown(uow, t),
                        day=places[t.id].day,
                        at=places[t.id].at,
                        reason=places[t.id].reason,
                        actions=actions_of(t, base, t.id in flagged),
                        radar=flagged.get(t.id),
                    )
                    for t in pending
                ],
                late=late,
                next_day=next_day,
            )


@dataclass(frozen=True, kw_only=True)
class _Place:
    day: date | None
    at: time | None
    reason: PlanReason


_STAYS = _Place(day=None, at=None, reason=PlanReason.STAYS)


class _Planner:
    """Gives the tasks their places, one by one: what one takes, the next
    does not have."""

    def __init__(self, agenda: Agenda, target: AgendaDay) -> None:
        self._agenda = agenda
        self._base: Day = agenda.base
        self._target = target
        self._taken: dict[date, list[tuple[int, int]]] = {}

    def place(self, task: Task, minutes: int, *, first: bool) -> _Place:
        """Where ``task`` goes, now taken."""
        repeats_today: bool = (
            task.recurrence is not None and task.recurrence.is_sub_daily
        )
        if repeats_today or not fits_on(task, self._base, self._target.day):
            return _STAYS
        day: AgendaDay = self._target
        if not day.has_room_for(minutes):
            # None has room either: it is as good there as anywhere
            day = next(
                (
                    d
                    for d in self._agenda.days
                    if d.day > day.day
                    and d.is_business_day
                    and d.has_room_for(minutes)
                    and fits_on(task, self._base, d.day)
                ),
                day,
            )
        day.planned += minutes

        wall: datetime = self._base.wall(task)
        at: time | None = None
        reason: PlanReason = PlanReason.ANY_TIME
        if first:
            at = self._free(day, minutes, None)
            reason = PlanReason.PUT_OFF
        elif self._agenda.has_time(wall):
            own: time = task.begins(wall).time()
            at = self._free(day, minutes, own)
            if at is not None:
                reason = PlanReason.SAME_TIME if at == own else PlanReason.FREE_SLOT
        if day is not self._target:
            reason = PlanReason.DAY_FULL
        return _Place(day=day.day, at=at, reason=reason)

    def _free(self, day: AgendaDay, minutes: int, wanted: time | None) -> time | None:
        """A free slot of ``day``, taken: at ``wanted``; else the first after
        it; else the first of the day. None when there is none."""
        busy: list[tuple[int, int]] = self._busy(day)
        start: int = self._since_start(time.fromisoformat(self._base.prefs.day_start))
        span: int = self._base.prefs.day_minutes
        starts: list[int] = list(range(start, start + span - minutes + 1, SLOT))
        if wanted is not None:
            own: int = self._since_start(wanted)
            starts = [own, *(s for s in starts if s > own), *starts]
        for at in starts:
            if all(at + minutes <= b or at >= e for b, e in busy):
                busy.append((at, at + minutes))
                return (
                    datetime.combine(
                        day.day, time.fromisoformat(self._base.prefs.day_start)
                    )
                    + timedelta(minutes=at)
                ).time()
        return None

    def _busy(self, day: AgendaDay) -> list[tuple[int, int]]:
        """What a day already has on its clock, from its start, in minutes."""
        if day.day not in self._taken:
            on: list[tuple[datetime, Task]] = [
                (self._base.wall(t), t) for t in day.tasks
            ] + day.coming
            starts: list[tuple[int, Task]] = [
                (self._since_start(t.begins(wall).time()), t)
                for wall, t in on
                if self._agenda.has_time(wall)
            ]
            self._taken[day.day] = [
                (at, at + t.estimated_duration_minutes) for at, t in starts
            ]
        return self._taken[day.day]

    def _since_start(self, at: time) -> int:
        """Minutes from the start of the user's day (negative before it)."""
        start: time = time.fromisoformat(self._base.prefs.day_start)
        return (at.hour - start.hour) * 60 + at.minute - start.minute


def _next_working_day(agenda: Agenda) -> AgendaDay:
    """The first day after today the user works on (tomorrow, when there is
    none near)."""
    ahead: list[AgendaDay] = agenda.days[1:]
    return next((d for d in ahead if d.is_business_day), ahead[0])
