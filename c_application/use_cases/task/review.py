"""A look back at the last whole week, and what is worth a minute.

It comes from what is already recorded, through the report: what was done
each day and how much of it late (the occurrences of an hourly series apart:
a glass of water weighs as much as a report), the week before to compare
with, and the habits, day by day. Then up to three suggestions: the estimates
that fall short, the task put off the most, the next day with too much.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from a_core import DTO
from b_domain.entities import Task
from b_domain.ports.use_case import UseCase
from b_domain.value_objects import UserId
from c_application.dtos.task_dtos import TaskOutputDTO
from c_application.use_cases.task.agenda import Agenda, collect_agenda
from c_application.use_cases.task.radar import RADAR_AFTER, radar_of
from c_application.use_cases.task.report import (
    AccuracyDTO,
    DayDTO,
    HourlySeriesDTO,
    ReportOutputDTO,
    ReportRequest,
    ReportUseCase,
    SeriesReportDTO,
)
from c_application.use_cases.task.series_slots import (
    LATE,
    MISSED,
    NO_SLOT,
    ON_TIME,
    SKIPPED,
)
from c_application.utils.recurrence_input import WEEK_STARTS

DONE: str = "done"
"""A habit's day that was done, on time or not."""

_WEEK: int = 7
# What the estimates are compared over: one week alone says little
_WEEKS_MEASURED: int = 4
_ENOUGH_TASKS: int = 5
_WORTH_TELLING: int = 10


@dataclass(frozen=True, kw_only=True)
class ReviewRequest(DTO):
    """The last whole week of one user."""

    user_id: str


@dataclass(frozen=True, kw_only=True)
class ReviewDayDTO(DTO):
    """What a day did, and how much of it after its deadline."""

    day: date
    done: int
    late: int


@dataclass(frozen=True, kw_only=True)
class HabitDTO(DTO):
    """A series that repeats at least every week, over the week.

    Attributes:
        series_id (str): The series.
        task_id (str): Its latest occurrence (what to open).
        title (str): Its latest occurrence's title.
        days (list[str]): One entry per day: "done", "missed", "skipped" or
            "none" (not planned). A day of an hourly one is done when every
            time of it was.
        done (int): Days done.
        missed (int): Days missed.
        in_a_row (int): Done in a row up to now; a skipped one does not
            break it (0 for an hourly one).
        hourly (bool): Whether it repeats within the day.
    """

    series_id: str
    task_id: str
    title: str
    days: list[str]
    done: int
    missed: int
    in_a_row: int = 0
    hourly: bool = False


@dataclass(frozen=True, kw_only=True)
class PutOffDTO(DTO):
    """The task put off the most, and how many times."""

    task: TaskOutputDTO
    times: int


@dataclass(frozen=True, kw_only=True)
class ReviewOutputDTO(DTO):
    """The week from ``start`` to ``end``, and what is worth a minute."""

    start: date
    end: date
    days: list[ReviewDayDTO] = field(default_factory=list)
    before_done: int = 0
    before_late: int = 0
    # The best kept first
    habits: list[HabitDTO] = field(default_factory=list)
    # How much longer than planned the tasks of the last weeks took (None:
    # close enough, or too few of them measured to say)
    longer_percent: int | None = None
    put_off: PutOffDTO | None = None
    # The first of the next days with more than it holds
    full_day: date | None = None

    @property
    def done(self) -> int:
        return sum(d.done for d in self.days)

    @property
    def late(self) -> int:
        return sum(d.late for d in self.days)


class ReviewUseCase(UseCase[ReviewRequest, ReviewOutputDTO]):
    """Look back at the last whole week."""

    async def execute(self, request: ReviewRequest) -> ReviewOutputDTO:
        """Build it.

        Raises:
            ValidationException: If the user ID is invalid.
        """
        user_id: UserId = UserId.from_string(
            request.user_id, error_msg="Invalid user ID."
        )
        async with self.uow as uow:
            agenda: Agenda = await collect_agenda(uow, user_id, self.clock.now(), _WEEK)
            open_ones: list[Task] = [t for d in agenda.days for t in d.tasks]
            flagged = await radar_of(
                uow,
                user_id,
                agenda.base.prefs,
                open_ones,
                agenda.base.today,
                agenda.base.zone,
            )
            worst: Task | None = max(
                (
                    t
                    for t in open_ones
                    if t.id in flagged and flagged[t.id].postponed >= RADAR_AFTER
                ),
                key=lambda t: flagged[t.id].postponed,
                default=None,
            )
            put_off: PutOffDTO | None = (
                PutOffDTO(
                    task=await agenda.base.shown(uow, worst),
                    times=flagged[worst.id].postponed,
                )
                if worst is not None
                else None
            )

        today: date = agenda.base.today
        into: int = (
            today.weekday() - WEEK_STARTS[agenda.base.prefs.week_start]
        ) % _WEEK
        end: date = today - timedelta(days=into + 1)
        report: ReportOutputDTO = await ReportUseCase(
            self._uow_factory, self.clock
        ).execute(
            ReportRequest(
                user_id=request.user_id,
                start=end - timedelta(days=_WEEK * _WEEKS_MEASURED - 1),
                end=end,
            )
        )
        week: list[ReviewDayDTO] = [_day(d) for d in report.days[-_WEEK:]]
        before: list[ReviewDayDTO] = [_day(d) for d in report.days[-2 * _WEEK : -_WEEK]]
        habits: list[HabitDTO] = [
            *(_habit(s) for s in report.series if _is_habit(s)),
            *(
                _hourly_habit(s)
                for s in report.hourly
                if any(d.slots for d in s.days[-_WEEK:])
            ),
        ]
        habits.sort(key=lambda h: (-_kept(h), -h.in_a_row, h.title.lower()))
        return ReviewOutputDTO(
            start=week[0].day,
            end=end,
            days=week,
            before_done=sum(d.done for d in before),
            before_late=sum(d.late for d in before),
            habits=habits,
            longer_percent=_longer(report.accuracy),
            put_off=put_off,
            full_day=next(
                (d.day for d in agenda.days[1:] if d.day_off is None and d.over > 0),
                None,
            ),
        )


def _day(day: DayDTO) -> ReviewDayDTO:
    return ReviewDayDTO(
        day=day.day, done=day.done - day.hourly, late=day.late - day.hourly_late
    )


def _is_habit(series: SeriesReportDTO) -> bool:
    """Planned in the week, and at least twice in it and the one before (a
    monthly bill is not a habit)."""
    planned: list[bool] = [k != NO_SLOT for k in series.timeline]
    return any(planned[-_WEEK:]) and sum(planned[-2 * _WEEK :]) > 1


def _habit(series: SeriesReportDTO) -> HabitDTO:
    days: list[str] = [
        DONE if k in (ON_TIME, LATE) else k for k in series.timeline[-_WEEK:]
    ]
    return HabitDTO(
        series_id=series.series_id,
        task_id=series.task_id,
        title=series.title,
        days=days,
        done=days.count(DONE),
        missed=days.count(MISSED),
        in_a_row=series.in_a_row,
    )


def _hourly_habit(series: HourlySeriesDTO) -> HabitDTO:
    days: list[str] = [
        NO_SLOT if not d.slots else DONE if d.done >= d.slots else MISSED
        for d in series.days[-_WEEK:]
    ]
    return HabitDTO(
        series_id=series.series_id,
        task_id=series.task_id,
        title=series.title,
        days=days,
        done=days.count(DONE),
        missed=days.count(MISSED),
        hourly=True,
    )


def _kept(habit: HabitDTO) -> float:
    """How much of it was done, what was skipped on purpose aside."""
    return habit.done / (habit.done + habit.missed or 1)


def _longer(accuracy: list[AccuracyDTO]) -> int | None:
    """How much longer than planned, in percent, when it is worth telling."""
    every: AccuracyDTO | None = next((a for a in accuracy if a.label == "all"), None)
    if every is None or every.tasks < _ENOUGH_TASKS:
        return None
    longer: int = round(100 * (every.actual_minutes / every.estimated_minutes - 1))
    return longer if longer >= _WORTH_TELLING else None


__all__ = [
    "DONE",
    "MISSED",
    "NO_SLOT",
    "SKIPPED",
    "HabitDTO",
    "PutOffDTO",
    "ReviewDayDTO",
    "ReviewOutputDTO",
    "ReviewRequest",
    "ReviewUseCase",
]
