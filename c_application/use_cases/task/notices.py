"""What to tell somebody whose app is closed, and when.

Whoever sends notices asks, every so often, for those whose moment came since
the last time. The moments:

- **a task with a time**, before it takes its place on the clock (a hard
  deadline: before its estimate), whatever the hour: as long before as the
  user chose, and as many times. One that repeats is not told further ahead
  than it comes again (every day: not a day before). A series whose occurrence
  was left open is still told for the next ones, three at most: after that it
  is not being followed;
- **a timer** still running at the end of the day it started in (as part of
  the day's end, when that is told too);
- **the morning**, at the start of the day: what it holds, the late ones
  counted. Not when it holds nothing;
- **the end of the day**: what is left of it.

On a day off only the first two: there is no day to begin or to close.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise

from a_core import DTO
from b_domain.entities import Task, TimeEntry
from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.ports.use_case import UseCase
from b_domain.value_objects import UserId
from b_domain.value_objects.notices import NoticeKey, NoticeKind
from c_application.dtos.task_dtos import TaskOutputDTO
from c_application.use_cases.task.agenda import day_off
from c_application.use_cases.task.capacity import day_load
from c_application.use_cases.task.timer import day_end_after
from c_application.use_cases.task.today import Day, collect_day
from c_application.utils.work_calendar import load_work_calendar

_FOLLOWED: int = 3
"""How many occurrences after one left open are still told."""

_MORNING: timedelta = timedelta(hours=4)
"""For how long a morning's is worth reading."""

_BEFORE_MIDNIGHT: time = time(23, 45)
"""A day that ends past midnight is closed before it, while it is that day."""


@dataclass(frozen=True, kw_only=True)
class NoticesRequest(DTO):
    """The notices whose moment came after ``since``, until now; and, of
    those already ``told`` (their keys), which are not true any more."""

    user_id: str
    since: datetime
    told: Sequence[str] = ()


@dataclass(frozen=True, kw_only=True)
class NoticeDTO(DTO):
    """Something to tell.

    Attributes:
        key (str): Which one it is (``NoticeKey``): told once.
        until (datetime): After this there is no point in telling it.
    """

    key: str
    until: datetime


@dataclass(frozen=True, kw_only=True)
class TaskNoticeDTO(NoticeDTO):
    """A task about to start.

    Attributes:
        task (TaskOutputDTO): The task.
        starts (datetime): When, where the user is.
        by (datetime | None): When it has to be done, for a hard deadline.
        coming (bool): It is an occurrence that does not exist yet: ``task``
            is the one before it, still open.
        days_ahead (int): How many days from now it starts (0: today).
    """

    task: TaskOutputDTO
    starts: datetime
    by: datetime | None = None
    coming: bool = False
    days_ahead: int = 0


@dataclass(frozen=True, kw_only=True)
class TimerNoticeDTO(NoticeDTO):
    """A timer that still runs: whose, and since when, where the user is."""

    task_id: str
    title: str
    since: datetime


@dataclass(frozen=True, kw_only=True)
class MorningNoticeDTO(NoticeDTO):
    """What the day holds.

    Attributes:
        tasks (int): How many are due today.
        late (int): How many are late.
        minutes (int): How long they all take.
        first (TaskOutputDTO | None): The first with a time.
        first_at (datetime | None): When it starts, where the user is.
    """

    tasks: int
    late: int
    minutes: int
    first: TaskOutputDTO | None = None
    first_at: datetime | None = None


@dataclass(frozen=True, kw_only=True)
class CloseNoticeDTO(NoticeDTO):
    """The end of the day: how many of its tasks are left, how many were
    done, and the timer that still runs."""

    left: int
    done: int
    timer: TimerNoticeDTO | None = None


@dataclass(frozen=True, kw_only=True)
class NoticesOutputDTO(DTO):
    """What to tell, by its moment; ``gone``: the keys told that are not true
    any more (the task was done, moved or started, the timer stopped)."""

    notices: list[NoticeDTO] = field(default_factory=list)
    gone: list[str] = field(default_factory=list)


class NoticesUseCase(UseCase[NoticesRequest, NoticesOutputDTO]):
    """Find what one user is to be told now."""

    async def execute(self, request: NoticesRequest) -> NoticesOutputDTO:
        """Find it.

        Raises:
            ValidationException: If the user ID is invalid.
            InvalidValueError: If a key told is not one.
        """
        user_id: UserId = UserId.from_string(
            request.user_id, error_msg="Invalid user ID."
        )
        async with self.uow as uow:
            day: Day = await collect_day(uow, user_id, self.clock.now(), None)
            teller = _Teller(
                uow=uow,
                user_id=user_id,
                day=day,
                since=_aware(request.since),
                now=_aware(day.now),
                entry=await uow.time_entries.get_active_for_user(user_id),
            )
            return NoticesOutputDTO(
                notices=await teller.notices(),
                gone=[k for k in request.told if not teller.holds(NoticeKey.parse(k))],
            )


@dataclass(frozen=True, kw_only=True)
class _Start:
    """When a task takes its place on the clock: ``at`` (where the user is),
    due at ``due``; ``coming``: as an occurrence not created yet."""

    at: datetime
    due: datetime
    coming: bool


@dataclass(kw_only=True)
class _Teller:
    uow: UnitOfWork
    user_id: UserId
    day: Day
    since: datetime
    now: datetime
    entry: TimeEntry | None

    @property
    def _open(self) -> list[Task]:
        return self.day.overdue + self.day.due_today + self.day.later

    def _is_now(self, at: datetime, until: datetime) -> bool:
        return self.since < at <= self.now < until

    async def notices(self) -> list[NoticeDTO]:
        kinds: frozenset[NoticeKind] = self.day.prefs.notice_kinds
        found: list[tuple[datetime, NoticeDTO]] = []
        if NoticeKind.TASK in kinds:
            found += [n for task in self._open for n in self._of_task(task)]
        # The end of the day tells of the timer too
        timer: TimerNoticeDTO | None = await self._timer()
        if NoticeKind.MORNING in kinds or NoticeKind.CLOSE in kinds:
            is_off: bool = await self._is_off()
            if NoticeKind.MORNING in kinds and not is_off:
                found += await self._morning()
            if NoticeKind.CLOSE in kinds and not is_off:
                closing = self._close(timer if NoticeKind.TIMER in kinds else None)
                timer = None if closing else timer
                found += closing
        if timer is not None and NoticeKind.TIMER in kinds:
            found.append((self.now, timer))
        return [notice for _, notice in sorted(found, key=lambda f: f[0])]

    def holds(self, key: NoticeKey) -> bool:
        """Whether what was told is still so (a day's is, for that day)."""
        if key.kind is NoticeKind.TIMER:
            return self.entry is not None and str(self.entry.id) == key.of
        if key.kind is NoticeKind.TASK:
            return not self._is_running(key.of) and any(
                start.at == key.at
                for task in self._open
                if str(task.id) == key.of
                for start in self._starts(task)
            )
        return True

    def _is_running(self, task_id: str) -> bool:
        return self.entry is not None and str(self.entry.task_id) == task_id

    # ----------------------------------------------------------------- tasks

    def _starts(self, task: Task) -> Iterator[_Start]:
        """When a task with a time starts, and its next occurrences."""
        assert task.due_date is not None
        # The rule's own values, which may be instants or wall-clock times
        for n, value in enumerate(
            [
                task.due_date.value,
                *task.upcoming_occurrences(
                    task.due_date.materialize(),
                    self.now + self.day.prefs.notice_leads[0] + timedelta(days=2),
                    limit=_FOLLOWED,
                ),
            ]
        ):
            due: datetime = self.day.wall_of(value)
            if due.time() == self.day.prefs.default_due_clock:
                continue
            yield _Start(
                at=task.begins(due).replace(tzinfo=self.day.zone),
                due=due.replace(tzinfo=self.day.zone),
                coming=n > 0,
            )

    def _of_task(self, task: Task) -> Iterator[tuple[datetime, NoticeDTO]]:
        # A subtask due with its parent is left to it
        if self.day.due_with_parent(task) or self._is_running(str(task.id)):
            return
        for start in self._starts(task):
            # Until it is late
            until: datetime = (
                start.due
                if task.strict_due
                else start.at + timedelta(minutes=task.estimated_duration_minutes)
            )
            come: list[timedelta] = [
                lead
                for lead in self.day.prefs.notice_leads
                if self._is_now(start.at - lead, until)
                # Whoever changed it since then was looking at it
                and _aware(task.updated_at) <= start.at - lead
            ]
            # Of two that came together, after a while down, the last
            if not come or not self._is_worth(task, come[-1]):
                continue
            key = NoticeKey(
                kind=NoticeKind.TASK,
                of=str(task.id),
                at=start.at.astimezone(UTC),
                before=int(come[-1].total_seconds() // 60),
            )
            today: date = self.now.astimezone(self.day.zone).date()
            yield (
                start.at - come[-1],
                TaskNoticeDTO(
                    key=str(key),
                    until=until,
                    task=self.day.output(task),
                    starts=start.at,
                    by=start.due if task.strict_due else None,
                    coming=start.coming,
                    days_ahead=(start.at.date() - today).days,
                ),
            )

    def _is_worth(self, task: Task, lead: timedelta) -> bool:
        """Whether a task is told that long before: one that repeats, not
        further ahead than it comes again."""
        assert task.due_date is not None
        first: datetime = task.due_date.materialize()
        times: list[datetime] = [
            self.day.wall_of(value)
            for value in [
                task.due_date.value,
                *task.upcoming_occurrences(
                    first, first, _FOLLOWED, include_sub_daily=True, at_least=_FOLLOWED
                ),
            ]
        ]
        return all(lead < after - before for before, after in pairwise(times))

    async def _timer(self) -> TimerNoticeDTO | None:
        if self.entry is None:
            return None
        since: datetime = _aware(self.entry.start_time)
        end: datetime = day_end_after(since, self.day.prefs)
        until: datetime = end + timedelta(hours=12)
        if not self._is_now(end, until):
            return None
        task: Task | None = await self.uow.tasks.get_by_id(
            self.entry.task_id, self.user_id
        )
        return TimerNoticeDTO(
            key=str(NoticeKey(kind=NoticeKind.TIMER, of=str(self.entry.id))),
            until=until,
            task_id=str(self.entry.task_id),
            title=str(task.title) if task else "a deleted task",
            since=since.astimezone(self.day.zone),
        )

    # ------------------------------------------------------------------- day

    async def _is_off(self) -> bool:
        calendar = await load_work_calendar(self.uow, self.user_id, self.day.prefs)
        return day_off(calendar, self.day.today) is not None

    def _on_the_day(self, at: time, days: int = 0) -> datetime:
        day: date = self.day.today + timedelta(days=days)
        return datetime.combine(day, at, tzinfo=self.day.zone)

    def _counted(self, tasks: list[Task]) -> int:
        """How many, a subtask due with its parent left to it."""
        return sum(1 for task in tasks if not self.day.due_with_parent(task))

    async def _morning(self) -> list[tuple[datetime, NoticeDTO]]:
        at: datetime = self._on_the_day(_clock(self.day.prefs.day_start))
        until: datetime = at + _MORNING
        tasks: int = self._counted(self.day.due_today)
        late: int = self._counted(self.day.overdue)
        if not self._is_now(at, until) or tasks + late == 0:
            return []
        starts: list[tuple[datetime, Task]] = sorted(
            (
                (start.at, task)
                for task in self.day.due_today
                for start in self._starts(task)
                if not start.coming
            ),
            key=lambda s: s[0],
        )
        load = await day_load(
            self.uow, self.user_id, self.day.prefs, self.day.today, self.now
        )
        notice = MorningNoticeDTO(
            key=str(NoticeKey(kind=NoticeKind.MORNING, of=str(self.day.today))),
            until=until,
            tasks=tasks,
            late=late,
            minutes=load.planned_minutes,
            first=self.day.output(starts[0][1]) if starts else None,
            first_at=starts[0][0] if starts else None,
        )
        return [(at, notice)]

    def _close(self, timer: TimerNoticeDTO | None) -> list[tuple[datetime, NoticeDTO]]:
        begins: datetime = self._on_the_day(_clock(self.day.prefs.day_start))
        at: datetime = min(
            begins + timedelta(minutes=self.day.prefs.day_minutes),
            self._on_the_day(_BEFORE_MIDNIGHT),
        )
        until: datetime = self._on_the_day(time(), days=1)
        if not self._is_now(at, until):
            return []
        notice = CloseNoticeDTO(
            key=str(NoticeKey(kind=NoticeKind.CLOSE, of=str(self.day.today))),
            until=until,
            left=self._counted(
                [
                    t
                    for t in self.day.overdue + self.day.due_today
                    if self.day.wall(t).date() == self.day.today
                ]
            ),
            done=len(self.day.done),
            timer=timer,
        )
        return [(at, notice)]


def _clock(text: str) -> time:
    hours, minutes = (int(part) for part in text.split(":"))
    return time(hours, minutes)


def _aware(moment: datetime) -> datetime:
    """An instant as aware (naive values are UTC)."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
