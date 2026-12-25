"""The days ahead: what each one holds and how full it is.

From today on, day by day: the open tasks on their days (the late ones on
today), the occurrences a recurring one will still have, each day's load
against its time, and the days off by name; of a whole week, what was done on
its days already gone too. The end of the day's plan
(``plan_rest``) and the evening out of a week (``even_out``) are worked out
on it.

**A day ahead counts the occurrences to come** in its load, which do not
exist yet: a week that ignored them would call free a day that is not. The
warning of a full day (``capacity``) still counts only what exists.
"""

from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta

from a_core import DTO
from a_core.exceptions import ValidationException
from b_domain.entities import Task
from b_domain.ports.repositories.filters import TaskFilter
from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.ports.use_case import UseCase
from b_domain.value_objects import TaskId, TaskStatus, UserId
from b_domain.value_objects.work_calendar import CalendarDay, WorkCalendar
from c_application.dtos.task_dtos import DayLoadDTO, TaskOutputDTO
from c_application.use_cases.task.capacity import available_minutes, planned_by_day
from c_application.use_cases.task.today import Day, collect_day, undated
from c_application.utils.date_input import end_of_day
from c_application.utils.week import WEEK, first_of_week
from c_application.utils.work_calendar import load_work_calendar

MAX_DAYS: int = 62
"""How many days an agenda may have."""


@dataclass(frozen=True, kw_only=True)
class AgendaRequest(DTO):
    """The next days of one user, today included; ``as_chosen``: in whole
    weeks when they see them so (``whole_weeks``), this one and the next."""

    user_id: str
    days: int = 7
    as_chosen: bool = False


@dataclass(frozen=True, kw_only=True)
class AgendaDayDTO(DTO):
    """One day: its load and its tasks, those with a time first, in its
    order (a late one, on today, among those with none)."""

    day: date
    load: DayLoadDTO
    # The user works on it (their work days, holidays and own days)
    is_business_day: bool = True
    # A holiday or a day off of theirs: its name (may be empty); None: not one
    day_off: str | None = None
    tasks: list[TaskOutputDTO] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class GoneDayDTO(DTO):
    """A day of this week already gone: what was done on it, in that order. A
    subtask done on its parent's day is left to it, and what repeats within
    the day is there once."""

    day: date
    # As in ``AgendaDayDTO``
    day_off: str | None = None
    done: list[TaskOutputDTO] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class AgendaOutputDTO(DTO):
    """The days, from today, and the open tasks with no date (the last
    added first). In whole weeks, ``gone`` are this one's days before today,
    and ``next_week`` the first day of the next one (None: not in weeks)."""

    today: date
    gone: list[GoneDayDTO] = field(default_factory=list)
    next_week: date | None = None
    days: list[AgendaDayDTO] = field(default_factory=list)
    undated: list[TaskOutputDTO] = field(default_factory=list)


@dataclass(kw_only=True)
class AgendaDay:
    """A day of the agenda, as tasks. ``coming`` are the occurrences that do
    not exist yet: when, and the task they follow."""

    day: date
    planned: int
    available: int
    is_business_day: bool
    day_off: str | None
    tasks: list[Task] = field(default_factory=list)
    coming: list[tuple[datetime, Task]] = field(default_factory=list)

    @property
    def over(self) -> int:
        """How many minutes do not fit (zero or less: it fits)."""
        return self.planned - self.available

    def has_room_for(self, minutes: int) -> bool:
        """Whether that much more fits (never on a day off)."""
        return self.day_off is None and self.over + minutes <= 0


@dataclass(kw_only=True)
class Agenda:
    """The days ahead, from today (``base``: today, as ``today`` has it)."""

    base: Day
    calendar: WorkCalendar
    days: list[AgendaDay]

    def has_time(self, moment: datetime) -> bool:
        """Whether a wall-clock due date has a time of its own: other than
        the one a day typed alone gets."""
        return moment.time() != self.base.prefs.default_due_clock

    def order(
        self, task: Task, moment: datetime, late: bool = False
    ) -> tuple[bool, datetime, datetime]:
        """The order in a day: by time, then those with none, as they were
        added."""
        return late or not self.has_time(moment), moment, task.created_at


async def collect_agenda(
    uow: UnitOfWork, user_id: UserId, now: datetime, days: int
) -> Agenda:
    """The user's next ``days`` days, today included."""
    return await agenda_from(
        uow, user_id, await collect_day(uow, user_id, now, None), days
    )


async def agenda_from(uow: UnitOfWork, user_id: UserId, base: Day, days: int) -> Agenda:
    """The next ``days`` days of ``base``'s user, from its day on."""
    now: datetime = base.now
    calendar: WorkCalendar = await load_work_calendar(uow, user_id, base.prefs)
    dates: list[date] = [base.today + timedelta(days=n) for n in range(days)]
    planned: dict[date, int] = await planned_by_day(
        uow, user_id, base.prefs, dates, now
    )
    ahead: dict[date, AgendaDay] = {}
    for day in dates:
        off: str | None = day_off(calendar, day)
        ahead[day] = AgendaDay(
            day=day,
            planned=planned[day],
            available=0 if off is not None else available_minutes(base.prefs, day, now),
            is_business_day=calendar.is_business_day(day),
            day_off=off,
        )
    ahead[base.today].tasks = base.overdue + base.due_today
    for task in base.later:
        on: AgendaDay | None = ahead.get(base.wall(task).date())
        if on is not None:
            on.tasks.append(task)

    until: datetime = end_of_day(dates[-1], base.prefs.timezone)
    for task in base.overdue + base.due_today + base.later:
        if task.parent_id is not None:
            continue
        for occurrence in task.upcoming_occurrences(now, until):
            wall: datetime = base.wall_of(occurrence)
            on = ahead.get(wall.date())
            if on is not None:
                on.coming.append((wall, task))
                on.planned += task.estimated_duration_minutes
    return Agenda(base=base, calendar=calendar, days=list(ahead.values()))


async def _gone(
    uow: UnitOfWork, user_id: UserId, agenda: Agenda, first: date
) -> list[GoneDayDTO]:
    """The days from ``first`` until yesterday, with what was done on each."""
    base: Day = agenda.base
    days: dict[date, dict[TaskId, Task]] = {
        first + timedelta(days=n): {} for n in range((base.today - first).days)
    }
    if not days:
        return []
    start: datetime = datetime.combine(first, time(), tzinfo=base.zone)
    done: list[tuple[datetime, Task]] = [
        (t.completed_at, t)
        for t in await uow.tasks.list(
            TaskFilter(
                user_id=user_id,
                status=TaskStatus.DONE,
                updated_after=start.astimezone(UTC),
                limit=10_000,
            )
        )
        if t.completed_at is not None
    ]
    when: dict[TaskId, date] = {t.id: base.day_of(moment) for moment, t in done}
    for _, task in sorted(done, key=lambda d: d[0]):
        day: date = when[task.id]
        if day not in days:
            continue
        if task.parent_id is not None:
            if when.get(task.parent_id) == day:
                continue
            parent: Task | None = await uow.tasks.get_by_id(task.parent_id, user_id)
            if parent is not None:
                base.parents[task.parent_id] = parent
        days[day].setdefault(task.series_id or task.id, task)
    return [
        GoneDayDTO(
            day=gone,
            day_off=day_off(agenda.calendar, gone),
            done=[await base.shown(uow, t) for t in on.values()],
        )
        for gone, on in days.items()
    ]


def day_off(calendar: WorkCalendar, day: date) -> str | None:
    """The name of a holiday, or of the user's own day off (may be empty);
    None when ``day`` is neither. A weekend is not one: it has time."""
    own: CalendarDay | None = calendar.own_day(day)
    if own is not None:
        return own.name if own.is_day_off else None
    return calendar.holiday(day) if calendar.counts_as_holiday(day) else None


async def day_output(uow: UnitOfWork, agenda: Agenda, day: AgendaDay) -> AgendaDayDTO:
    """A day of the agenda, as it is shown."""
    base: Day = agenda.base
    late: set[int] = {id(t) for t in base.overdue}
    entries: list[tuple[tuple[bool, datetime, datetime], TaskOutputDTO]] = [
        (agenda.order(t, base.wall(t), id(t) in late), await base.shown(uow, t))
        for t in day.tasks
    ]
    entries += [
        (
            agenda.order(t, wall),
            replace(
                base.output(t),
                due_date=wall,
                deadline=None,
                is_overdue=False,
                is_projected=True,
                snoozed_from=None,
                running_since=None,
                time_spent_minutes=0,
            ),
        )
        for wall, t in day.coming
    ]
    return AgendaDayDTO(
        day=day.day,
        load=DayLoadDTO(
            day=day.day,
            planned_minutes=day.planned,
            available_minutes=day.available,
            is_today=day.day == base.today,
        ),
        is_business_day=day.is_business_day,
        day_off=day.day_off,
        tasks=[dto for _, dto in sorted(entries, key=lambda e: e[0])],
    )


class AgendaUseCase(UseCase[AgendaRequest, AgendaOutputDTO]):
    """Build the days ahead."""

    async def execute(self, request: AgendaRequest) -> AgendaOutputDTO:
        """Build them.

        Raises:
            ValidationException: If the user ID is invalid, or the days are
                none or too many.
        """
        user_id: UserId = UserId.from_string(
            request.user_id, error_msg="Invalid user ID."
        )
        if not 1 <= request.days <= MAX_DAYS:
            raise ValidationException(f"An agenda has 1 to {MAX_DAYS} days.")
        async with self.uow as uow:
            base: Day = await collect_day(uow, user_id, self.clock.now(), None)
            days: int = request.days
            first: date | None = None
            if request.as_chosen and base.prefs.whole_weeks:
                first = first_of_week(base.today, base.prefs.week_start)
                days = 2 * WEEK - (base.today - first).days
            agenda: Agenda = await agenda_from(uow, user_id, base, days)
            waiting: list[Task] = await uow.tasks.list(undated(user_id))
            waiting.sort(key=lambda t: t.created_at, reverse=True)
            return AgendaOutputDTO(
                today=base.today,
                gone=await _gone(uow, user_id, agenda, first) if first else [],
                next_week=first + timedelta(days=WEEK) if first else None,
                days=[await day_output(uow, agenda, d) for d in agenda.days],
                undated=[await base.shown(uow, t) for t in waiting],
            )


__all__ = [
    "Agenda",
    "AgendaDay",
    "AgendaDayDTO",
    "AgendaOutputDTO",
    "AgendaRequest",
    "AgendaUseCase",
    "GoneDayDTO",
    "agenda_from",
    "collect_agenda",
    "day_off",
    "day_output",
]
