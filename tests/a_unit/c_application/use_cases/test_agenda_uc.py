"""The days ahead, the plan for what is left at the end of the day, and a
week evened out.

The fake clock is moved to Monday 2026-12-21, 20:00 by hand; the user is in
UTC, their day goes from 08:00 to 18:00 (9 hours for tasks, with the margin),
they work Monday to Friday and the 25th is a day off of theirs.
"""

from datetime import UTC, date, datetime, time, timedelta

import pytest

from a_core.exceptions import EntityNotFound, ValidationException
from b_domain.entities import User
from b_domain.value_objects import RecurrenceInterval
from b_domain.value_objects.work_calendar import CalendarDay, CalendarDayKind
from c_application.dtos.recurrence_dtos import RecurrenceInputDTO
from c_application.dtos.task_dtos import (
    AddSubtasksInputDTO,
    CreateTaskInputDTO,
    TaskByUserRequest,
    TaskOutputDTO,
)
from c_application.use_cases import (
    AddSubtasksUseCase,
    AgendaUseCase,
    CompleteTaskUseCase,
    CreateTaskUseCase,
    EvenOutUseCase,
    FitInUseCase,
    PlanRestUseCase,
    SnoozeTaskUseCase,
)
from c_application.use_cases.task.agenda import AgendaOutputDTO, AgendaRequest
from c_application.use_cases.task.even_out import EvenOutRequest
from c_application.use_cases.task.fit_in import FitInRequest
from c_application.use_cases.task.plan_rest import (
    PlannedTaskDTO,
    PlanReason,
    PlanRestOutputDTO,
    PlanRestRequest,
)
from c_application.use_cases.task.snooze import SnoozeTaskRequest
from tests.conftest import FakeClock, FakeUowFactory, UseCaseDeps

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]

R = PlanReason
MONDAY = date(2026, 12, 21)


def on(day: int) -> date:
    return date(2026, 12, day)


@pytest.fixture
async def user(fake_uow_factory: FakeUowFactory, fake_clock: FakeClock) -> User:
    created = User.create(username="will", email="will@test.com")
    created.preferences = created.preferences.update(
        day_start="08:00", day_end="18:00", day_margin=10
    )
    async with fake_uow_factory() as uow:
        await uow.users.add(created)
        await uow.calendar_days.save(
            created.id,
            CalendarDay(day=on(25), kind=CalendarDayKind.DAY_OFF, name="Christmas"),
        )
    fake_clock.set_time(datetime(2026, 12, 21, 20, 0, tzinfo=UTC))
    return created


async def add(
    deps: UseCaseDeps,
    user: User,
    title: str,
    due: str | None,
    minutes: int,
    **k: object,
) -> TaskOutputDTO:
    return await CreateTaskUseCase(**deps).execute(
        CreateTaskInputDTO(
            user_id=str(user.id),
            title=title,
            due_date=due,
            estimated_minutes=minutes,
            **k,  # type: ignore[arg-type]
        )
    )


def repeats(every: RecurrenceInterval, start: str, **k: object) -> RecurrenceInputDTO:
    return RecurrenceInputDTO(frequency=every, start_date=start, **k)  # type: ignore[arg-type]


async def agenda(deps: UseCaseDeps, user: User, days: int = 7) -> AgendaOutputDTO:
    return await AgendaUseCase(**deps).execute(
        AgendaRequest(user_id=str(user.id), days=days)
    )


async def plan(deps: UseCaseDeps, user: User) -> PlanRestOutputDTO:
    return await PlanRestUseCase(**deps).execute(PlanRestRequest(user_id=str(user.id)))


def placed(planned: PlannedTaskDTO) -> tuple[str, date | None, time | None, R]:
    return planned.task.title, planned.day, planned.at, planned.reason


async def even(deps: UseCaseDeps, user: User) -> list[tuple[str, date]]:
    done = await EvenOutUseCase(**deps).execute(EvenOutRequest(user_id=str(user.id)))
    return [(m.title, m.day) for m in done.moves]


async def test_each_day_has_its_tasks_and_its_load(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    await add(deps, user, "Bill", "yesterday 10:00", 10)
    await add(deps, user, "Coffee", "today", 15)
    await add(deps, user, "Sketch", "tomorrow", 30)
    await add(deps, user, "Dentist", "tomorrow 10:00", 60)
    await add(deps, user, "Far", "2026-12-28", 60)
    await add(deps, user, "First idea", None, 60)
    await add(deps, user, "Second idea", None, 30)

    out = await agenda(deps, user)

    assert out.today == MONDAY
    assert [d.day for d in out.days] == [MONDAY + timedelta(days=n) for n in range(7)]
    today, tomorrow, *_, friday, saturday, _ = out.days
    assert [t.title for t in today.tasks] == ["Bill", "Coffee"]
    # Its day is over: no time left, and what is late counts
    assert (today.load.planned_minutes, today.load.available_minutes) == (25, 0)
    assert today.load.is_today
    assert [t.title for t in tomorrow.tasks] == ["Dentist", "Sketch"]
    assert (tomorrow.load.planned_minutes, tomorrow.load.available_minutes) == (90, 540)
    assert (friday.day_off, friday.is_business_day) == ("Christmas", False)
    assert friday.load.available_minutes == 0
    # A weekend has time, and is not a day of work
    assert (saturday.day_off, saturday.is_business_day) == (None, False)
    assert saturday.load.available_minutes == 540
    assert {t.title for t in out.undated} == {"First idea", "Second idea"}


async def test_the_occurrences_to_come_are_there_and_count(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    await add(
        deps,
        user,
        "Gym",
        None,
        60,
        recurrence=repeats(RecurrenceInterval.DAILY, "today 19:30"),
    )

    out = await agenda(deps, user, days=3)

    assert [
        [(t.title, t.is_projected, t.due_date) for t in d.tasks] for d in out.days
    ] == [
        [("Gym", False, datetime(2026, 12, 21, 19, 30))],
        [("Gym", True, datetime(2026, 12, 22, 19, 30))],
        [("Gym", True, datetime(2026, 12, 23, 19, 30))],
    ]
    assert [d.load.planned_minutes for d in out.days] == [60, 60, 60]


async def test_an_agenda_has_some_days(
    use_case_context: UseCaseDeps, user: User
) -> None:
    for days in (0, 63):
        with pytest.raises(ValidationException):
            await agenda(use_case_context, user, days)
        with pytest.raises(ValidationException):
            await EvenOutUseCase(**use_case_context).execute(
                EvenOutRequest(user_id=str(user.id), days=days)
            )


async def test_the_plan_of_the_design(
    use_case_context: UseCaseDeps, user: User, fake_clock: FakeClock
) -> None:
    deps = use_case_context
    fake_clock.set_time(datetime(2026, 12, 21, 9, 0, tzinfo=UTC))
    call = await add(deps, user, "Call the accountant", "today 12:00", 20)
    for hour in ("13:00", "14:00", "16:00"):
        await SnoozeTaskUseCase(**deps).execute(
            SnoozeTaskRequest(user_id=str(user.id), task_id_prefix=call.id, to=hour)
        )
    await add(deps, user, "Write the web app backlog", "today 14:00", 30)
    await add(deps, user, "Buy coffee beans", "today", 15)
    for title, due, minutes in (
        ("Morning review", "tomorrow 08:00", 15),
        ("Sketch the screens", "tomorrow 09:00", 30),
        ("Dentist", "tomorrow 10:00", 60),
        ("Backlog 07, part 1", "tomorrow 11:30", 120),
    ):
        await add(deps, user, title, due, minutes)
    done = await add(deps, user, "Done", "today 09:00", 15)
    await CompleteTaskUseCase(**deps).execute(
        TaskByUserRequest(task_id_prefix=done.id, user_id=str(user.id))
    )
    fake_clock.set_time(datetime(2026, 12, 21, 20, 0, tzinfo=UTC))

    out = await plan(deps, user)

    assert (out.done_count, out.late, out.next_day.day) == (1, 0, on(22))
    assert [placed(p) for p in out.left] == [
        ("Write the web app backlog", on(22), time(14, 0), R.SAME_TIME),
        ("Call the accountant", on(22), time(8, 30), R.PUT_OFF),
        ("Buy coffee beans", on(22), None, R.ANY_TIME),
    ]
    assert out.left[1].radar is not None and out.left[1].radar.postponed == 3
    # Tomorrow as it is now, with nothing of the plan on it
    assert out.next_day.load.planned_minutes == 225
    assert len(out.next_day.tasks) == 4


async def test_a_taken_time_goes_to_the_next_free_slot(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    await add(deps, user, "Dentist", "tomorrow 14:00", 60)
    await add(deps, user, "One", "today 14:00", 30)
    await add(deps, user, "Two", "today 14:30", 30)
    await add(deps, user, "Late in the day", "today 17:45", 60)
    # No slot is long enough: the longest free time is under 7 hours
    await add(deps, user, "Whole day", "today 09:00", 400)

    out = await plan(deps, user)

    assert {p.task.title: (p.day, p.at, p.reason) for p in out.left} == {
        "Whole day": (on(22), None, R.ANY_TIME),
        "One": (on(22), time(15, 0), R.FREE_SLOT),
        "Two": (on(22), time(15, 30), R.FREE_SLOT),
        # Tuesday is full by then; its own time may go past the day's end
        "Late in the day": (on(23), time(17, 45), R.DAY_FULL),
    }


async def test_a_day_off_and_a_full_day_are_passed_over(
    use_case_context: UseCaseDeps, user: User, fake_clock: FakeClock
) -> None:
    deps = use_case_context
    fake_clock.set_time(datetime(2026, 12, 24, 20, 0, tzinfo=UTC))
    await add(deps, user, "Big", "2026-12-28", 530)
    await add(deps, user, "Bigger than any day", "today", 600)
    await add(deps, user, "Small", "today", 30)

    out = await plan(deps, user)

    # Friday is Christmas, then the weekend: Monday, which is full
    assert out.next_day.day == on(28)
    assert [placed(p) for p in out.left] == [
        ("Bigger than any day", on(28), None, R.ANY_TIME),
        ("Small", on(29), None, R.DAY_FULL),
    ]


async def test_what_has_no_place_to_go_stays(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    habit = repeats(RecurrenceInterval.DAILY, "today 18:00", catch_up=True)
    await add(deps, user, "Habit", None, 30, recurrence=habit)
    hourly = repeats(RecurrenceInterval.HOURLY, "today 19:00", interval=2)
    await add(deps, user, "Water", None, 5, recurrence=hourly)
    parent = await add(deps, user, "Report", "tomorrow 09:00", 60)
    await AddSubtasksUseCase(**deps).execute(
        AddSubtasksInputDTO(
            user_id=str(user.id),
            parent_id=parent.id,
            titles=["Numbers"],
            due_date="today 18:00",
        )
    )

    out = await plan(deps, user)

    assert {(p.task.title, p.day, p.reason) for p in out.left} == {
        ("Habit", None, R.STAYS),
        ("Water", None, R.STAYS),
        ("Numbers", None, R.STAYS),
    }


async def test_many_late_ones_are_counted_not_planned(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    for n in range(3):
        await add(deps, user, f"Late {n}", "2026-12-10", 30)
    assert (len((await plan(deps, user)).left), (await plan(deps, user)).late) == (3, 0)

    await add(deps, user, "Late 3", "2026-12-10", 30)
    await add(deps, user, "Of today", "today", 30)

    out = await plan(deps, user)
    assert ([p.task.title for p in out.left], out.late) == (["Of today"], 4)


async def test_a_full_day_gives_what_it_can_to_the_lightest(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    await add(deps, user, "Tuesday's", "tomorrow", 195)
    await add(deps, user, "Backlog", "2026-12-23 09:30", 480)
    await add(deps, user, "Decide", "2026-12-23", 30)
    await add(deps, user, "Release notes", "2026-12-23", 90)
    await add(deps, user, "Deadline", "2026-12-23", 120, strict_due=True)
    await add(deps, user, "Thursday's", "2026-12-24", 180)

    # Wednesday has 720 of 540: the notes first, then the other
    assert await even(deps, user) == [("Release notes", on(24)), ("Decide", on(22))]


async def test_nothing_moves_when_every_day_fits_or_none_has_room(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    await add(deps, user, "Light", "tomorrow", 60)
    assert await even(deps, user) == []

    await add(deps, user, "Too long for any day", "tomorrow", 600)
    assert await even(deps, user) == [("Light", on(23))]


async def test_a_task_with_no_time_fits_in_the_day(
    use_case_context: UseCaseDeps, user: User, fake_clock: FakeClock
) -> None:
    deps = use_case_context

    async def fits(minutes: int, clock: str = "10:12") -> str | None:
        hour, minute = (int(part) for part in clock.split(":"))
        fake_clock.set_time(datetime(2026, 12, 21, hour, minute, 30, tzinfo=UTC))
        coffee = await add(deps, user, f"Coffee {minutes} {clock}", "today", minutes)
        found = await FitInUseCase(**deps).execute(
            FitInRequest(user_id=str(user.id), task_id_prefix=coffee.id)
        )
        return f"{found.at:%H:%M}" if found.at else None

    assert await fits(15) == "10:15"
    # Before the day starts, at its start
    assert await fits(15, "06:00") == "08:00"
    await add(deps, user, "Report", "today 09:00", 90)
    gym = await add(deps, user, "Gym", "today 12:00", 60)
    done = await add(deps, user, "Lunch", "today 13:00", 55)
    await CompleteTaskUseCase(**deps).execute(
        TaskByUserRequest(user_id=str(user.id), task_id_prefix=done.id)
    )
    assert await fits(15) == "10:30"
    assert await fits(90) == "10:30"
    # After the gym and the lunch, on a quarter
    assert await fits(100) == "14:00"
    # Its own time is not in its way
    moved = await FitInUseCase(**deps).execute(
        FitInRequest(user_id=str(user.id), task_id_prefix=gym.id)
    )
    assert moved.at == datetime(2026, 12, 21, 10, 30)
    assert await fits(240) == "14:00"
    assert await fits(241) is None
    assert await fits(15, "17:50") is None
    with pytest.raises(EntityNotFound):
        await FitInUseCase(**deps).execute(
            FitInRequest(user_id=str(user.id), task_id_prefix="abcdef12")
        )
