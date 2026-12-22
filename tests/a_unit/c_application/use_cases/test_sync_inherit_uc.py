"""An edit made while another device closed the task goes on to the next."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from b_domain.entities import Task
from b_domain.value_objects import RecurrenceInterval, Title, UserId
from b_domain.value_objects.dates import AxiomDate
from b_domain.value_objects.recurrences import SimpleIntervalRule
from b_domain.value_objects.sync import SyncEntity
from b_domain.value_objects.task_history import (
    FieldChange,
    TaskAction,
    TaskHistoryEntry,
)
from c_application.use_cases.sync._inherit import hand_on_edits
from tests.conftest import FakeSyncStore, FakeUowFactory

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]

NOW = datetime(2026, 1, 5, 12, tzinfo=UTC)
USER = UserId(uuid4())


def _chain(length: int) -> list[Task]:
    """A daily series: each occurrence made from the one before it."""
    due = datetime(2026, 1, 4, 9, tzinfo=UTC)
    tasks = [
        Task.create(
            now=NOW,
            user_id=USER,
            title=Title("Study"),
            due_date=due,
            is_floating=False,
            recurrence=SimpleIntervalRule(
                frequency=RecurrenceInterval.DAILY, start_date=AxiomDate.fixed(due)
            ),
        )
    ]
    while len(tasks) < length:
        following = tasks[-1].create_next_occurrence(NOW)
        assert following is not None
        tasks.append(following)
    return tasks


def _edited(task: Task, minutes: int = 0, **changes: str) -> TaskHistoryEntry:
    return TaskHistoryEntry(
        task_id=task.id,
        user_id=USER,
        occurred_at=NOW + timedelta(minutes=minutes),
        action=TaskAction.EDITED,
        changes=tuple(
            FieldChange(field=name, before=None, after=value)
            for name, value in changes.items()
        ),
        previous=task.snapshot(),
    )


async def _handed(
    uow_factory: FakeUowFactory, tasks: list[Task], entries: list[TaskHistoryEntry]
) -> dict[int, dict[str, object]]:
    """What the rule writes, by the occurrence's place in the series."""
    async with uow_factory() as uow:
        for task in tasks:
            await uow.tasks.add(task)
        await uow.task_history.add_many(entries)
        await hand_on_edits(uow, {tasks[0].id}, USER)
        assert isinstance(uow.sync, FakeSyncStore)
        plans = uow.sync.plans
    place = {task.id.value: n for n, task in enumerate(tasks)}
    rows = [row for plan in plans for row in plan.rows]
    assert all(row.entity is SyncEntity.TASK and row.create is None for row in rows)
    # Written as it is, with no clock: any edit wins over it
    assert all(not plan.clocks for plan in plans)
    return {place[row.entity_id]: dict(row.fields) for row in rows}


async def test_along_the_series(fake_uow_factory: FakeUowFactory) -> None:
    tasks = _chain(3)
    entry = _edited(tasks[0], title="Law", tags="#exam")
    tasks[0].title = Title("Law")
    tasks[0].tags = frozenset({"exam", "a"})

    handed = await _handed(fake_uow_factory, tasks, [entry])

    assert handed == {
        1: {"title": "Law", "tags": " a exam "},
        2: {"title": "Law", "tags": " a exam "},
    }


async def test_what_the_next_one_changed_goes_on_from_it(
    fake_uow_factory: FakeUowFactory,
) -> None:
    tasks = _chain(3)
    entries = [_edited(tasks[0], title="Law"), _edited(tasks[1], title="Maths")]
    tasks[0].title = Title("Law")
    tasks[1].title = Title("Maths")

    assert await _handed(fake_uow_factory, tasks, entries) == {2: {"title": "Maths"}}


async def test_an_edit_after_it_closed_stays_there(
    fake_uow_factory: FakeUowFactory,
) -> None:
    tasks = _chain(3)
    first = tasks[0]
    known = _edited(first, title="Law")
    first.title = Title("Law")
    first.mark_as_cancelled(NOW)
    alone = _edited(first, 5, title="Law (late)", priority="high")
    first.title = Title("Law (late)")
    # The second one, closed too, corrected on its own
    tasks[1].mark_as_cancelled(NOW)
    second = _edited(tasks[1], 6, title="Law (home)")
    tasks[1].title = Title("Law (home)")

    handed = await _handed(fake_uow_factory, tasks, [known, alone, second])

    assert handed == {2: {"title": "Law"}}


async def test_a_measured_average_keeps_the_estimate(
    fake_uow_factory: FakeUowFactory,
) -> None:
    tasks = _chain(2)
    entry = _edited(tasks[0], estimate="50")
    tasks[0].estimated_duration_minutes = 50
    tasks[0].average_duration_minutes = 20

    assert await _handed(fake_uow_factory, tasks, [entry]) == {}


async def test_nothing_past_a_deleted_one(fake_uow_factory: FakeUowFactory) -> None:
    tasks = _chain(2)
    entry = _edited(tasks[0], title="Law")
    tasks[0].title = Title("Law")
    tasks[1].deleted_at = NOW

    assert await _handed(fake_uow_factory, tasks, [entry]) == {}
