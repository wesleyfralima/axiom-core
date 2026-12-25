"""What is told with the app closed, and when.

Monday 2026-12-21; the user is in São Paulo (UTC-3), their day goes from 08:00
to 22:00, and the 25th is a day off of theirs. ``at`` moves the clock to a
time of theirs and asks for what came in the minute before.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from a_core.exceptions import InvalidValueError, ValidationException
from b_domain.entities import User
from b_domain.value_objects import RecurrenceInterval
from b_domain.value_objects.notices import NoticeKey, NoticeKind
from b_domain.value_objects.work_calendar import CalendarDay, CalendarDayKind
from c_application.dtos.recurrence_dtos import RecurrenceInputDTO
from c_application.dtos.task_dtos import (
    AddSubtasksInputDTO,
    CreateTaskInputDTO,
    TaskByUserRequest,
    TaskOutputDTO,
    UpdateTaskInputDTO,
)
from c_application.use_cases import (
    AddSubtasksUseCase,
    CompleteTaskUseCase,
    CreateTaskUseCase,
    NoticesUseCase,
    PauseTaskUseCase,
    StartTaskUseCase,
    UpdateTaskUseCase,
)
from c_application.use_cases.task.notices import (
    CloseNoticeDTO,
    MorningNoticeDTO,
    NoticeDTO,
    NoticesOutputDTO,
    NoticesRequest,
    TaskNoticeDTO,
    TimerNoticeDTO,
)
from c_application.use_cases.task.timer import TimerRequest
from tests.conftest import FakeClock, FakeUowFactory, UseCaseDeps

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]

HOME = ZoneInfo("America/Sao_Paulo")
MINUTE = timedelta(minutes=1)


def moment(clock: str, day: int = 21) -> datetime:
    return datetime.fromisoformat(f"2026-12-{day} {clock}").replace(tzinfo=HOME)


class Phone:
    """The user's, asked what it is told."""

    def __init__(
        self, deps: UseCaseDeps, clock: FakeClock, uow: FakeUowFactory, user: User
    ) -> None:
        self.deps, self.clock, self.uow, self.user = deps, clock, uow, user

    async def add(
        self, title: str, due: str | None, minutes: int = 30, **k: Any
    ) -> TaskOutputDTO:
        return await CreateTaskUseCase(**self.deps).execute(
            CreateTaskInputDTO(
                user_id=str(self.user.id),
                title=title,
                due_date=due,
                estimated_minutes=minutes,
                **k,
            )
        )

    async def daily(self, title: str, start: str, **k: Any) -> TaskOutputDTO:
        every = RecurrenceInputDTO(
            frequency=RecurrenceInterval.DAILY, start_date=start, **k
        )
        return await self.add(title, start, recurrence=every)

    async def timer(self, task: TaskOutputDTO, stop: bool = False) -> None:
        use_case = PauseTaskUseCase if stop else StartTaskUseCase
        await use_case(**self.deps).execute(
            TimerRequest(user_id=str(self.user.id), task_id_prefix=task.id)
        )

    async def done(self, task: TaskOutputDTO) -> None:
        await CompleteTaskUseCase(**self.deps).execute(
            TaskByUserRequest(user_id=str(self.user.id), task_id_prefix=task.id)
        )

    async def change(self, task: TaskOutputDTO, **k: Any) -> None:
        await UpdateTaskUseCase(**self.deps).execute(
            UpdateTaskInputDTO(user_id=str(self.user.id), task_id_prefix=task.id, **k)
        )

    async def prefer(self, **preferences: Any) -> None:
        async with self.uow() as uow:
            user = await uow.users.get_by_id(self.user.id)
            assert user is not None
            user.preferences = user.preferences.update(**preferences)

    async def ask(
        self, now: datetime, since: datetime | None = None, told: tuple[str, ...] = ()
    ) -> NoticesOutputDTO:
        self.clock.set_time(now.astimezone(UTC))
        return await NoticesUseCase(**self.deps).execute(
            NoticesRequest(
                user_id=str(self.user.id), since=since or now - MINUTE, told=told
            )
        )

    async def at(self, clock: str, day: int = 21) -> list[NoticeDTO]:
        return (await self.ask(moment(clock, day))).notices


@pytest.fixture
async def phone(
    use_case_context: UseCaseDeps,
    fake_uow_factory: FakeUowFactory,
    fake_clock: FakeClock,
) -> Phone:
    user = User.create(username="will", email="will@test.com")
    user.preferences = user.preferences.update(
        timezone="America/Sao_Paulo", day_start="08:00", day_end="22:00"
    )
    async with fake_uow_factory() as uow:
        await uow.users.add(user)
        await uow.calendar_days.save(
            user.id,
            CalendarDay(
                day=date(2026, 12, 25), kind=CalendarDayKind.DAY_OFF, name="Christmas"
            ),
        )
    fake_clock.set_time(moment("06:00").astimezone(UTC))
    return Phone(use_case_context, fake_clock, fake_uow_factory, user)


async def test_a_task_ten_minutes_before(phone: Phone) -> None:
    dentist = await phone.add("Dentist", "today 10:00", 60)
    await phone.add("Some day this week", "today")
    await phone.add("Idea", None)

    assert await phone.at("09:49") == []
    [told] = await phone.at("09:50")
    assert await phone.at("09:51") == []

    assert isinstance(told, TaskNoticeDTO)
    assert told.task.title == "Dentist" and not told.coming and told.by is None
    assert (told.starts, told.until) == (moment("10:00"), moment("11:00"))
    assert NoticeKey.parse(told.key) == NoticeKey(
        kind=NoticeKind.TASK, of=dentist.id, at=moment("10:00")
    )


async def test_a_hard_deadline_before_its_estimate(phone: Phone) -> None:
    await phone.add("Report", "today 18:00", 90, strict_due=True)

    [told] = await phone.at("16:20")

    assert isinstance(told, TaskNoticeDTO)
    assert (told.starts, told.by) == (moment("16:30"), moment("18:00"))
    assert told.until == moment("18:00")


async def test_what_was_missed_is_told_until_it_is_late(phone: Phone) -> None:
    await phone.add("Dentist", "today 10:00", 60)
    since = moment("09:40")

    assert len((await phone.ask(moment("10:59"), since)).notices) == 1
    assert (await phone.ask(moment("11:00"), since)).notices == []


async def test_not_what_somebody_just_did_or_does(phone: Phone) -> None:
    call = await phone.add("Call", "today 10:00")
    await phone.add("Bus", "today 10:00")
    phone.clock.set_time(moment("09:45").astimezone(UTC))
    await phone.timer(call)
    # Typed five minutes before it
    phone.clock.set_time(moment("09:55").astimezone(UTC))
    await phone.add("Meeting", "today 10:00")

    out = await phone.ask(moment("09:55"), moment("09:40"))

    assert [n.task.title for n in out.notices if isinstance(n, TaskNoticeDTO)] == [
        "Bus"
    ]


async def test_a_step_is_left_to_its_task(phone: Phone) -> None:
    trip = await phone.add("Pack", "today 10:00", 60)
    await AddSubtasksUseCase(**phone.deps).execute(
        AddSubtasksInputDTO(
            user_id=str(phone.user.id),
            parent_id=trip.id,
            titles=["Clothes", "Papers"],
        )
    )

    assert len(await phone.at("09:50")) == 1


async def test_a_series_left_open_is_told_three_times_more(phone: Phone) -> None:
    await phone.prefer(notices="task")
    await phone.daily("Pill", "2026-12-21 07:00")

    told = [await phone.at("06:50", day) for day in (21, 22, 23, 24, 25)]

    assert [
        [n.coming for n in day if isinstance(n, TaskNoticeDTO)] for day in told
    ] == [
        [False],
        [True],
        [True],
        [True],
        [],
    ]


async def test_the_timer_left_running(phone: Phone) -> None:
    await phone.prefer(notices="timer")
    report = await phone.add("Report", "today 14:00")
    phone.clock.set_time(moment("14:05").astimezone(UTC))
    await phone.timer(report)

    assert await phone.at("21:59") == []
    [told] = await phone.at("22:00")

    assert isinstance(told, TimerNoticeDTO)
    assert (told.title, told.since) == ("Report", moment("14:05"))
    assert (await phone.ask(moment("22:01"), told=(told.key,))).gone == []
    await phone.timer(report, stop=True)
    assert (await phone.ask(moment("22:02"), told=(told.key,))).gone == [told.key]


async def test_the_morning(phone: Phone) -> None:
    await phone.add("Bill", "2026-12-20 10:00", 10)
    await phone.add("Dentist", "today 10:00", 60)
    await phone.add("Coffee", "today", 15)

    [told] = await phone.at("08:00")

    assert isinstance(told, MorningNoticeDTO)
    assert (told.tasks, told.late, told.minutes) == (2, 1, 85)
    assert told.first is not None and told.first.title == "Dentist"
    assert told.first_at == moment("10:00")


async def test_a_morning_with_nothing(phone: Phone) -> None:
    assert await phone.at("08:00") == []


async def test_the_end_of_the_day(phone: Phone) -> None:
    await phone.add("Old bill", "2026-12-20 10:00")
    coffee = await phone.add("Coffee", "today")
    report = await phone.add("Report", "today 14:00")
    phone.clock.set_time(moment("14:00").astimezone(UTC))
    await phone.done(coffee)
    await phone.timer(report)

    # One notice, with the timer in it
    [told] = await phone.at("22:00")

    assert isinstance(told, CloseNoticeDTO)
    assert (told.left, told.done) == (1, 1)
    assert told.timer is not None and told.timer.title == "Report"
    assert (await phone.ask(moment("22:01"), told=(told.key,))).gone == []


async def test_a_day_that_ends_past_midnight(phone: Phone) -> None:
    await phone.prefer(day_end="01:00")

    assert len(await phone.at("23:45")) == 1
    assert await phone.at("01:00", 22) == []


async def test_a_day_off_only_has_its_hours(phone: Phone) -> None:
    await phone.add("Lunch", "2026-12-25 12:00")
    dishes = await phone.add("Dishes", "2026-12-25 14:00")

    assert await phone.at("08:00", 25) == []
    assert len(await phone.at("11:50", 25)) == 1
    phone.clock.set_time(moment("14:00", 25).astimezone(UTC))
    await phone.timer(dishes)
    [told] = await phone.at("22:00", 25)
    assert isinstance(told, TimerNoticeDTO)


async def test_what_was_told_and_is_not_so_any_more(phone: Phone) -> None:
    tasks = [await phone.add(t, "today 10:00") for t in ("Bath", "Bus", "Call", "Mail")]
    keys = tuple(n.key for n in await phone.at("09:50"))
    assert len(keys) == 4

    phone.clock.set_time(moment("09:52").astimezone(UTC))
    await phone.done(tasks[0])
    await phone.change(tasks[1], due_date="today 10:30")
    await phone.timer(tasks[2])
    out = await phone.ask(moment("09:53"), told=keys)

    assert sorted(out.gone) == sorted(
        k for k in keys if not k.startswith(f"task:{tasks[3].id}")
    )


async def test_only_the_kinds_wanted(phone: Phone) -> None:
    await phone.add("Dentist", "today 10:00")
    await phone.prefer(notices="none")

    assert await phone.at("08:00") == []
    assert await phone.at("09:50") == []
    assert await phone.at("22:00") == []


async def test_a_moment_with_no_zone_is_utc(phone: Phone) -> None:
    await phone.add("Dentist", "today 10:00")
    since = datetime(2026, 12, 21, 12, 49)

    assert len((await phone.ask(moment("09:50"), since)).notices) == 1


async def test_refusals(phone: Phone) -> None:
    with pytest.raises(ValidationException):
        await NoticesUseCase(**phone.deps).execute(
            NoticesRequest(user_id="?", since=moment("10:00"))
        )
    for key in ("bird:1", "task:1@noon"):
        with pytest.raises(InvalidValueError):
            NoticeKey.parse(key)


async def test_the_preferences(phone: Phone) -> None:
    prefs = User.create(username="ann", email="ann@test.com").preferences
    assert prefs.notices == "task,timer,morning,close"
    assert prefs.update(notices="close, Task").notices == "task,close"
    assert prefs.update(notices="none").notice_kinds == frozenset()
    for wrong in ({"notices": "bird"}, {"notice_shows": "x"}, {"notice_delay": 0}):
        with pytest.raises(InvalidValueError):
            prefs.update(**wrong)
