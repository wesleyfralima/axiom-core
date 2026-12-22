"""Two devices closed the same task: what is left after they sync."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from b_domain.entities import Task, User
from b_domain.value_objects import RecurrenceInterval, TaskId, Title
from b_domain.value_objects.sync import SyncEntity
from b_domain.value_objects.task_history import TaskAction, TaskHistoryEntry
from c_application.dtos.recurrence_dtos import RecurrenceInputDTO
from c_application.dtos.task_dtos import (
    CreateTaskInputDTO,
    TaskByUserRequest,
    UpdateTaskInputDTO,
)
from c_application.use_cases import (
    CompleteTaskUseCase,
    CreateTaskUseCase,
    ReopenTaskUseCase,
    UpdateTaskUseCase,
)
from c_application.use_cases.sync._mend import bring_back_undone, tasks_of
from c_application.use_cases.task.report import _last_closings
from tests.conftest import FakeUowFactory, UseCaseDeps

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]

NOW = datetime(2026, 1, 5, 12, tzinfo=UTC)
DAILY = RecurrenceInputDTO(frequency=RecurrenceInterval.DAILY)


@pytest.fixture
async def user(fake_uow_factory: FakeUowFactory) -> User:
    created = User.create(username="wesley", email="wesley@test.com")
    await fake_uow_factory().users.add(created)
    return created


def _entry(
    task_id: TaskId,
    user: User,
    action: TaskAction,
    minutes: int = 0,
    caused_by: UUID | None = None,
    undoes: UUID | None = None,
) -> TaskHistoryEntry:
    return TaskHistoryEntry(
        task_id=task_id,
        user_id=user.id,
        occurred_at=NOW + timedelta(minutes=minutes),
        action=action,
        caused_by=caused_by,
        undoes=undoes,
    )


async def _taken_away(uow_factory: FakeUowFactory, user: User) -> Task:
    """A next occurrence, gone."""
    task = Task.create(now=NOW, user_id=user.id, title=Title("Study"))
    task.deleted_at = NOW
    async with uow_factory() as uow:
        await uow.tasks.add(task)
    return task


@pytest.mark.parametrize(
    ("case", "back"),
    [
        ("another device's closing stands", 1),
        ("both undid theirs", 0),
        ("the user deleted it", 0),
        ("the user undid the delete", 1),
        ("the user made it, not a closing", 0),
        ("undone here, closed there", 1),
        ("undone here, closed and reopened there", 0),
    ],
)
async def test_a_next_occurrence_comes_back_only_while_a_closing_stands(
    fake_uow_factory: FakeUowFactory, user: User, case: str, back: int
) -> None:
    task = await _taken_away(fake_uow_factory, user)
    mine, theirs = uuid4(), uuid4()
    made_here = _entry(task.id, user, TaskAction.CREATED, caused_by=mine)
    made_there = _entry(task.id, user, TaskAction.CREATED, 1, caused_by=theirs)
    entries = [
        made_here,
        made_there,
        _entry(task.id, user, TaskAction.UNDONE, 2, undoes=mine),
    ]
    deleted = _entry(task.id, user, TaskAction.DELETED, 3)
    match case:
        case "both undid theirs":
            entries.append(_entry(task.id, user, TaskAction.UNDONE, 3, undoes=theirs))
        case "the user deleted it":
            entries.append(deleted)
        case "the user undid the delete":
            entries += [
                deleted,
                _entry(task.id, user, TaskAction.UNDONE, 4, undoes=deleted.entry_id),
            ]
        case "the user made it, not a closing":
            entries = [_entry(task.id, user, TaskAction.CREATED)]
        case "undone here, closed there" | "undone here, closed and reopened there":
            made = _entry(task.id, user, TaskAction.CREATED)
            entries = [
                made,
                _entry(task.id, user, TaskAction.COMPLETED, 1),
                _entry(task.id, user, TaskAction.UNDONE, 2, undoes=made.entry_id),
            ]
            if "reopened" in case:
                entries.append(_entry(task.id, user, TaskAction.REOPENED, 3))

    async with fake_uow_factory() as uow:
        await uow.task_history.add_many(entries)
        assert await bring_back_undone(uow, [task.id, TaskId(uuid4())], user.id) == back
        kept = await uow.tasks.get_by_id(task.id)

    assert kept is not None
    assert (kept.deleted_at is None) is bool(back)


async def test_the_task_a_change_is_about() -> None:
    task_id = uuid4()

    assert tasks_of(SyncEntity.TASK, task_id, None) == {TaskId(task_id)}
    assert tasks_of(SyncEntity.TASK_HISTORY, uuid4(), {"task_id": str(task_id)}) == {
        TaskId(task_id)
    }
    assert tasks_of(SyncEntity.TASK_HISTORY, uuid4(), None) == set()
    assert tasks_of(SyncEntity.CONTEXT, task_id, {"name": "Work"}) == set()


async def test_the_report_counts_done_over_a_cancel_made_elsewhere(user: User) -> None:
    task_id = TaskId(uuid4())
    done = _entry(task_id, user, TaskAction.COMPLETED)
    cancelled = _entry(task_id, user, TaskAction.CANCELLED, 1)
    reopened = _entry(task_id, user, TaskAction.REOPENED, 2)
    again = _entry(task_id, user, TaskAction.CANCELLED, 3)

    assert _last_closings([done, cancelled]) == {task_id: done}
    # Reopened in between: the user did change their mind
    assert _last_closings([done, reopened, again]) == {task_id: again}


async def test_repeating_again_after_a_reopen_is_another_series(
    use_case_context: UseCaseDeps, fake_uow_factory: FakeUowFactory, user: User
) -> None:
    created = await CreateTaskUseCase(**use_case_context).execute(
        CreateTaskInputDTO(
            user_id=str(user.id),
            title="Study",
            due_date="2026-01-04",
            recurrence=DAILY,
        )
    )
    task_id = TaskId.from_string(created.id)
    by = TaskByUserRequest(task_id_prefix=created.id, user_id=str(user.id))
    async with fake_uow_factory() as uow:
        task = await uow.tasks.get_by_id(task_id)
        assert task is not None
        following = task.create_next_occurrence(NOW)
        assert following is not None
        assert following.id == task.next_occurrence_id()
    await CompleteTaskUseCase(**use_case_context).execute(by)
    async with fake_uow_factory() as uow:
        await uow.tasks.add(following)
    await ReopenTaskUseCase(**use_case_context).execute(by)

    await UpdateTaskUseCase(**use_case_context).execute(
        UpdateTaskInputDTO(
            task_id_prefix=created.id, user_id=str(user.id), recurrence=DAILY
        )
    )

    async with fake_uow_factory() as uow:
        again = await uow.tasks.get_by_id(task_id)
    assert again is not None
    assert again.recurrence is not None
    assert again.series_id != following.series_id
    assert again.next_occurrence_id() != following.id
