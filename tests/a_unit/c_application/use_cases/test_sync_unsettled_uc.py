"""What the devices left for the user: noted by a sync, told until settled."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from b_domain.entities import Task, User
from b_domain.value_objects import RecurrenceInterval, TaskId, TaskStatus, Title, UserId
from b_domain.value_objects.dates import AxiomDate
from b_domain.value_objects.recurrences import SimpleIntervalRule
from b_domain.value_objects.sync import (
    Hlc,
    SyncEntity,
    SyncNote,
    SyncOperation,
    SyncState,
)
from b_domain.value_objects.task_history import (
    SERIES_ENDS,
    TaskAction,
    TaskHistoryEntry,
)
from c_application.dtos.sync_dtos import UnsettledDTO
from c_application.use_cases.sync._behind import sync_behind
from c_application.use_cases.sync._unsettled import find_unsettled, take_note
from tests.conftest import FakeSyncStore, FakeUnitOfWork, FakeUowFactory

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]

NOW = datetime(2026, 1, 5, 12, tzinfo=UTC)
DEVICE = uuid4()


@pytest.fixture
async def user(fake_uow_factory: FakeUowFactory) -> User:
    created = User.create(username="wesley", email="wesley@test.com")
    async with fake_uow_factory() as uow:
        await uow.users.add(created)
        await uow.sync.save_state(
            SyncState(
                server_url="https://sync.test",
                account_id=created.id.value,
                device_id=DEVICE,
                device_name="mint",
                clock=Hlc.start(DEVICE),
            )
        )
    return created


async def _task(
    uow_factory: FakeUowFactory,
    user: User,
    day: int = 5,
    status: TaskStatus = TaskStatus.PENDING,
    series: TaskId | None = None,
    task_id: TaskId | None = None,
) -> Task:
    """A daily task (or one more occurrence of ``series``)."""
    due = datetime(2026, 1, day, 9, tzinfo=UTC)
    task = Task.create(
        task_id=task_id,
        now=NOW,
        user_id=user.id,
        title=Title("Study"),
        due_date=due,
        is_floating=False,
        recurrence=SimpleIntervalRule(
            frequency=RecurrenceInterval.DAILY, start_date=AxiomDate.fixed(due)
        ),
        series_id=series,
    )
    task.status = status
    if status is TaskStatus.DONE:
        task.completed_at = NOW
    async with uow_factory() as uow:
        await uow.tasks.add(task)
    return task


async def _found(uow_factory: FakeUowFactory, user: User) -> list[UnsettledDTO]:
    async with uow_factory() as uow:
        return await find_unsettled(uow, user.id, NOW)


async def _note(
    uow_factory: FakeUowFactory,
    touched: set[TaskId],
    overruled: dict[UUID, str],
    now: datetime = NOW,
) -> tuple[SyncNote, ...]:
    async with uow_factory() as uow:
        await take_note(uow, touched, overruled, now)
        state = await uow.sync.state()
    assert state is not None
    return state.notes


async def test_a_note_is_taken_once_and_forgotten_after_a_day(
    fake_uow_factory: FakeUowFactory, user: User
) -> None:
    task = await _task(fake_uow_factory, user, status=TaskStatus.DONE)
    lost = {task.id.value: "cancelled", uuid4(): "cancelled"}  # one is gone

    [note] = await _note(fake_uow_factory, {task.id}, lost)
    again = await _note(fake_uow_factory, set(), lost, NOW + timedelta(hours=1))

    assert again == (note,)
    assert SyncNote.from_json(note.to_json()) == note
    [told] = await _found(fake_uow_factory, user)
    assert (told.kind, told.lost, told.status) == ("overruled", "cancelled", "done")
    assert await _note(fake_uow_factory, set(), {}, NOW + timedelta(days=1)) == ()


async def test_a_note_that_is_no_longer_so_is_not_told(
    fake_uow_factory: FakeUowFactory, user: User
) -> None:
    task = await _task(fake_uow_factory, user, status=TaskStatus.DONE)
    await _note(fake_uow_factory, set(), {task.id.value: "cancelled"})

    task.status = TaskStatus.REOPENED
    assert await _found(fake_uow_factory, user) == []
    task.status, task.deleted_at = TaskStatus.DONE, NOW
    assert await _found(fake_uow_factory, user) == []


async def test_a_series_ended_here_that_goes_on(
    fake_uow_factory: FakeUowFactory, user: User
) -> None:
    ended = await _task(fake_uow_factory, user, status=TaskStatus.DONE)
    cancel = TaskHistoryEntry(
        task_id=ended.id,
        user_id=user.id,
        occurred_at=NOW,
        action=TaskAction.CANCELLED,
        note=SERIES_ENDS,
        device_id=DEVICE,
    )
    async with fake_uow_factory() as uow:
        await uow.task_history.add_many([cancel])
    lost = {ended.id.value: "cancelled"}

    # It did end: nothing goes on
    assert [n.lost for n in await _note(fake_uow_factory, {ended.id}, {})] == []
    following = await _task(
        fake_uow_factory, user, 6, series=ended.id, task_id=ended.next_occurrence_id()
    )
    notes = await _note(fake_uow_factory, {ended.id}, lost)
    assert {n.lost for n in notes} == {"cancelled", SyncNote.ENDED}

    # The series says it all
    [told] = await _found(fake_uow_factory, user)
    assert (told.kind, told.other_id) == ("series_goes_on", str(following.id))
    following.status = TaskStatus.CANCELLED
    assert await _found(fake_uow_factory, user) == []


async def test_two_open_ones_of_a_series(
    fake_uow_factory: FakeUowFactory, user: User
) -> None:
    first = await _task(fake_uow_factory, user)
    last = await _task(fake_uow_factory, user, 7, series=first.id)

    [copy] = await _found(fake_uow_factory, user)
    assert (copy.kind, copy.task_id, copy.other_id, copy.followed) == (
        "open_twice",
        str(first.id),
        str(last.id),
        False,
    )
    await _task(
        fake_uow_factory,
        user,
        6,
        TaskStatus.DONE,
        first.id,
        first.next_occurrence_id(),
    )
    [told] = await _found(fake_uow_factory, user)
    assert told.followed


async def test_the_same_slot_twice(
    fake_uow_factory: FakeUowFactory, user: User
) -> None:
    first = await _task(fake_uow_factory, user, 4, TaskStatus.DONE)
    skipped = await _task(
        fake_uow_factory, user, 4, TaskStatus.CANCELLED, series=first.id
    )
    # The one that follows the first, moved to its day by the user
    await _task(
        fake_uow_factory,
        user,
        4,
        TaskStatus.DONE,
        first.id,
        first.next_occurrence_id(),
    )

    found = await _found(fake_uow_factory, user)

    assert {(u.kind, u.task_id, u.other_status) for u in found} == {
        ("same_day", str(skipped.id), "done")
    }


async def test_only_the_account_the_device_syncs_is_told(
    fake_uow_factory: FakeUowFactory, user: User
) -> None:
    first = await _task(fake_uow_factory, user)
    await _task(fake_uow_factory, user, 7, series=first.id)
    async with fake_uow_factory() as uow:
        assert await find_unsettled(uow, UserId(uuid4()), NOW) == []
        state = await uow.sync.state()
        assert state is not None
        await uow.sync.save_state(replace(state, account_id=uuid4()))
    assert await _found(fake_uow_factory, user) == []


@pytest.mark.parametrize(
    ("hours", "pending", "error", "told"),
    [
        (1, 0, None, None),
        (1, 2, None, None),  # automatic sync off: they wait on purpose
        (1, 0, "Offline.", None),  # nothing to send: the next one is as good
        (1, 2, "Offline.", False),
        (24, 0, None, True),
        (24, 0, "Offline.", True),
        (None, 2, None, True),
    ],
)
async def test_a_sync_that_failed_or_is_old(
    fake_uow_factory: FakeUowFactory,
    user: User,
    hours: int | None,
    pending: int,
    error: str | None,
    told: bool | None,
) -> None:
    op = SyncOperation(
        entity=SyncEntity.TASK,
        entity_id=uuid4(),
        field="title",
        value="x",
        hlc=Hlc.start(DEVICE),
    )
    async with fake_uow_factory() as uow:
        assert isinstance(uow, FakeUnitOfWork)
        state = await uow.sync.state()
        assert state is not None
        last = NOW - timedelta(hours=hours) if hours is not None else None
        await uow.sync.save_state(replace(state, last_sync_at=last, last_error=error))
        assert isinstance(uow.sync, FakeSyncStore)
        uow.sync.outbox = [op] * pending

        behind = await sync_behind(uow, user.id, NOW)
        assert await sync_behind(uow, UserId(uuid4()), NOW) is None

    assert (behind.old if behind else None) == told
