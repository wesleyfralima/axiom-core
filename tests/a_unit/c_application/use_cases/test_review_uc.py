"""The look back at the last whole week, and what is worth a minute.

The fake clock is put on Wednesday 2026-03-11, 12:00; the user is in UTC and
their week starts on Monday: the last one goes from March 2 to March 8.
"""

from datetime import UTC, date, datetime

import pytest

from b_domain.entities import User
from b_domain.value_objects import RecurrenceInterval
from c_application.dtos.task_dtos import (
    CreateTaskInputDTO,
    TaskByUserRequest,
    UpdateTaskInputDTO,
)
from c_application.use_cases import (
    CompleteTaskUseCase,
    CreateTaskUseCase,
    ReviewUseCase,
    UpdateTaskUseCase,
)
from c_application.use_cases.task.review import (
    HabitDTO,
    ReviewOutputDTO,
    ReviewRequest,
)
from tests.a_unit.c_application.use_cases.test_report_slots_uc import (
    _close,
    _daily,
    _open_one,
)
from tests.conftest import FakeClock, FakeUowFactory, UseCaseDeps

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]


@pytest.fixture
async def user(fake_uow_factory: FakeUowFactory, fake_clock: FakeClock) -> User:
    created = User.create(username="will", email="will@test.com")
    created.preferences = created.preferences.update(
        day_start="08:00", day_end="18:00", day_margin=10
    )
    async with fake_uow_factory() as uow:
        await uow.users.add(created)
    fake_clock.set_time(datetime(2026, 3, 11, 12, 0, tzinfo=UTC))
    return created


async def review(deps: UseCaseDeps, user: User) -> ReviewOutputDTO:
    return await ReviewUseCase(**deps).execute(ReviewRequest(user_id=str(user.id)))


async def add(deps: UseCaseDeps, user: User, title: str, due: str | None) -> str:
    made = await CreateTaskUseCase(**deps).execute(
        CreateTaskInputDTO(
            user_id=str(user.id), title=title, due_date=due, estimated_minutes=30
        )
    )
    return made.id


async def done(
    deps: UseCaseDeps, user: User, task: str, at: str, took: int | None = None
) -> None:
    await CompleteTaskUseCase(**deps).execute(
        TaskByUserRequest(
            task_id_prefix=task,
            user_id=str(user.id),
            completed_at=at,
            took_minutes=took,
        )
    )


async def test_the_last_week_day_by_day(
    use_case_context: UseCaseDeps, user: User, fake_uow_factory: FakeUowFactory
) -> None:
    deps = use_case_context
    for title, due, at in (
        ("The Sunday before", "2026-03-01 10:00", "2026-03-01 10:10"),
        ("Late the week before", "2026-02-24 10:00", "2026-02-25 10:00"),
        ("Two weeks before", "2026-02-20 10:00", "2026-02-20 10:00"),
        ("On time", "2026-03-02 10:00", "2026-03-02 10:20"),
        ("Late", "2026-03-02 10:00", "2026-03-02 15:00"),
        ("No date", None, "2026-03-08 23:00"),
        ("This week", "2026-03-09 10:00", "2026-03-09 10:00"),
    ):
        await done(deps, user, await add(deps, user, title, due), at)
    # A glass of water is not a task done
    water = await _daily(
        deps,
        user,
        "Water",
        "2026-03-03 08:00",
        frequency=RecurrenceInterval.HOURLY,
        interval=12,
    )
    await _close(deps, fake_uow_factory, user, water.id, at="2026-03-03 08:05")

    out = await review(deps, user)

    assert (out.start, out.end) == (date(2026, 3, 2), date(2026, 3, 8))
    assert [(d.done, d.late) for d in out.days] == [(2, 1), *[(0, 0)] * 5, (1, 0)]
    assert (out.done, out.late) == (3, 1)
    assert (out.before_done, out.before_late) == (2, 1)


async def test_the_habits_the_best_kept_first(
    use_case_context: UseCaseDeps, user: User, fake_uow_factory: FakeUowFactory
) -> None:
    deps = use_case_context

    async def live(title: str, days: str, **rule: object) -> None:
        """A series from March 2 on: each of its days, ``d``one or
        ``s``kipped; a dot stays as it is."""
        made = await _daily(deps, user, title, "2026-03-02 09:00", **rule)
        for how in days:
            now = await _open_one(fake_uow_factory, made.id)
            assert now.due_date is not None
            await _close(
                deps,
                fake_uow_factory,
                user,
                str(now.id),
                skip=how == "s",
                at=f"{now.due_date.value:%Y-%m-%d %H:%M}",
            )

    await live("Read", "dd")
    await live("Morning review", "dddddsddd")
    await live("Water", "ddd", frequency=RecurrenceInterval.HOURLY, interval=12)
    await live("Plan the week", "d", frequency=RecurrenceInterval.WEEKLY)
    await live("Pay the rent", "d", frequency=RecurrenceInterval.MONTHLY)

    out = await review(deps, user)

    def short(h: HabitDTO) -> tuple[str, str, int, int, int]:
        letters = {"done": "d", "missed": "m", "skipped": "s", "none": "-"}
        return (
            h.title,
            "".join(letters[d] for d in h.days),
            h.done,
            h.missed,
            h.in_a_row,
        )

    assert [short(h) for h in out.habits] == [
        # Skipped on purpose: it does not break it
        ("Morning review", "dddddsd", 6, 0, 8),
        ("Read", "ddmmmmm", 2, 5, 0),
        # Twice a day (09:00, 21:00): the second day only once
        ("Water", "dmmmmmm", 1, 6, 0),
    ]
    assert [h.hourly for h in out.habits] == [False, False, True]


async def test_a_habit_once_a_week_and_one_that_ended(
    use_case_context: UseCaseDeps, user: User, fake_uow_factory: FakeUowFactory
) -> None:
    deps = use_case_context
    plan = await _daily(
        deps,
        user,
        "Plan the week",
        "2026-02-22 18:00",
        frequency=RecurrenceInterval.WEEKLY,
    )
    await _daily(deps, user, "Not yet", "2026-03-10 18:00")
    for at in ("2026-02-22 18:10", "2026-03-01 18:10", "2026-03-08 18:10"):
        now = await _open_one(fake_uow_factory, plan.id)
        await _close(deps, fake_uow_factory, user, str(now.id), at=at)
    (habit,) = (await review(deps, user)).habits
    assert habit.days == ["none"] * 6 + ["done"]
    assert habit.in_a_row == 3


async def test_what_is_worth_a_minute(
    use_case_context: UseCaseDeps, user: User
) -> None:
    deps = use_case_context
    quiet = await review(deps, user)
    assert (quiet.done, quiet.habits) == (0, [])
    assert (quiet.longer_percent, quiet.put_off, quiet.full_day) == (None, None, None)

    # Four tasks say nothing; five do
    for n in range(4):
        task = await add(deps, user, f"Task {n}", f"2026-02-1{n + 6} 10:00")
        await done(deps, user, task, f"2026-02-1{n + 6} 10:30", took=36)
    assert (await review(deps, user)).longer_percent is None
    await done(
        deps, user, await add(deps, user, "Fifth", None), "2026-03-03 10:00", took=30
    )
    assert (await review(deps, user)).longer_percent == 16
    # Close enough to what was planned
    for n in range(5):
        await done(
            deps, user, await add(deps, user, f"Ok {n}", None), "2026-03-04 10:00", 30
        )
    assert (await review(deps, user)).longer_percent is None

    call = await add(deps, user, "Call the accountant", "today 16:00")
    bank = await add(deps, user, "Go to the bank", "today 16:00")
    for task, days in ((call, (12, 13, 14, 16)), (bank, (12, 13, 14))):
        for day in days:
            await UpdateTaskUseCase(**deps).execute(
                UpdateTaskInputDTO(
                    user_id=str(user.id),
                    task_id_prefix=task,
                    due_date=f"2026-03-{day} 16:00",
                )
            )
    for n in range(19):
        await add(deps, user, f"Too much {n}", "2026-03-13")
    out = await review(deps, user)
    assert out.put_off is not None
    assert (out.put_off.task.title, out.put_off.times) == ("Call the accountant", 4)
    assert out.full_day == date(2026, 3, 13)
