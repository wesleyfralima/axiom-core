"""A due date read the other way: the same hour everywhere, or one instant."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from b_domain.entities import User
from b_domain.value_objects import TaskId
from b_domain.value_objects.enums import RecurrenceInterval
from c_application.dtos.recurrence_dtos import RecurrenceInputDTO
from c_application.dtos.task_dtos import (
    CreateTaskInputDTO,
    GetTaskRequest,
    TaskOutputDTO,
    UpdateTaskInputDTO,
)
from c_application.use_cases import (
    CreateTaskUseCase,
    GetTaskUseCase,
    UndoUseCase,
    UpdateTaskUseCase,
)
from c_application.use_cases.task.undo import UndoRequest
from tests.conftest import FakeClock, FakeUowFactory, UseCaseDeps

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]

# 23:00 in São Paulo, on the 9th
INSTANT = datetime(2026, 3, 10, 2, tzinfo=UTC)
DAILY = RecurrenceInputDTO(
    frequency=RecurrenceInterval.DAILY, interval=1, end_date="2026-03-20"
)


@pytest.fixture
async def user(fake_uow_factory: FakeUowFactory) -> User:
    created = User.create(username="wesley", email="wesley@test.com")
    created.preferences = replace(created.preferences, timezone="America/Sao_Paulo")
    await fake_uow_factory().users.add(created)
    return created


async def _create(deps: UseCaseDeps, user: User, **kwargs: object) -> TaskOutputDTO:
    return await CreateTaskUseCase(**deps).execute(
        CreateTaskInputDTO(
            user_id=str(user.id),
            title="Call",
            **{"due_date": "2026-03-09 23:00", **kwargs},  # type: ignore[arg-type]
        )
    )


async def _edit(
    deps: UseCaseDeps, user: User, task: TaskOutputDTO, **kwargs: object
) -> TaskOutputDTO:
    return await UpdateTaskUseCase(**deps).execute(
        UpdateTaskInputDTO(task_id_prefix=task.id, user_id=str(user.id), **kwargs)  # type: ignore[arg-type]
    )


async def _read(deps: UseCaseDeps, user: User, task: TaskOutputDTO) -> TaskOutputDTO:
    return await GetTaskUseCase(**deps).execute(
        GetTaskRequest(task_id_prefix=task.id, user_id=str(user.id))
    )


async def test_an_hour_becomes_an_instant_and_back(
    use_case_context: UseCaseDeps, user: User
) -> None:
    task = await _create(use_case_context, user)
    assert not task.is_fixed

    fixed = await _edit(use_case_context, user, task, is_floating=False)
    assert (fixed.due_date, fixed.is_fixed) == (INSTANT, True)

    floating = await _edit(use_case_context, user, task, is_floating=True)
    assert (floating.due_date, floating.is_fixed) == (datetime(2026, 3, 9, 23), False)


async def test_nothing_to_read_another_way(
    use_case_context: UseCaseDeps, user: User
) -> None:
    dateless = await _create(use_case_context, user, due_date=None)
    same = await _edit(use_case_context, user, dateless, is_floating=False)
    assert (same.due_date, same.is_fixed) == (None, False)

    task = await _create(use_case_context, user)
    same = await _edit(use_case_context, user, task, is_floating=True)
    assert same.updated_at == task.updated_at


@pytest.mark.parametrize("edit", [{}, {"due_date": "2026-03-09 23:00"}])
async def test_a_series_goes_on_at_the_same_hour(
    use_case_context: UseCaseDeps,
    fake_uow_factory: FakeUowFactory,
    fake_clock: FakeClock,
    user: User,
    edit: dict[str, object],
) -> None:
    """The rule follows its due date: a fixed one with a rule still floating
    missed a day after it."""
    task = await _create(use_case_context, user, recurrence=DAILY)
    fixed = await _edit(use_case_context, user, task, is_floating=False, **edit)
    assert fixed.next_occurrences[0] == INSTANT.replace(day=11)

    async with fake_uow_factory() as uow:
        stored = await uow.tasks.get_by_id(TaskId.from_string(task.id), user.id)
    assert stored is not None
    following = stored.create_next_occurrence(fake_clock.now())
    assert following is not None and following.due_date is not None
    assert following.due_date.value == INSTANT.replace(day=11)

    floating = await _edit(use_case_context, user, task, is_floating=True)
    assert floating.due_date == datetime(2026, 3, 9, 23)
    assert floating.next_occurrences[0] == datetime(2026, 3, 10, 23)
    assert floating.recurrence is not None
    assert floating.recurrence.end_date == datetime(2026, 3, 20, 23, 59)


async def test_the_steps_due_with_it_are_read_as_it_is(
    use_case_context: UseCaseDeps, user: User
) -> None:
    task = await _create(use_case_context, user)
    with_it = await _create(use_case_context, user, parent_id=task.id, due_date=None)
    before = await _create(
        use_case_context, user, parent_id=task.id, due_date="2026-03-08 10:00"
    )

    await _edit(use_case_context, user, task, is_floating=False)
    assert (await _read(use_case_context, user, with_it)).due_date == INSTANT
    assert not (await _read(use_case_context, user, before)).is_fixed

    await UndoUseCase(**use_case_context).execute(UndoRequest(user_id=str(user.id)))
    assert not (await _read(use_case_context, user, task)).is_fixed
    assert not (await _read(use_case_context, user, with_it)).is_fixed
