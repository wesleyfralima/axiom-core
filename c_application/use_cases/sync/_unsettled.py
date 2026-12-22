"""What the devices left for the user to look at, once they synced.

Nothing here is an error: every device reached the same answer
(``SyncStatus``). But the answer may not be the user's — a cancel here lost to
a done elsewhere — or no rule can give one: two open occurrences of a series.
It is told, with a command to settle it, where the user looks: ``sync`` and
``today``.

- What a sync did not keep of this device's is known only as it happens: it is
  noted (``take_note``), on the device that did it, and told for a day.
- Two occurrences where there should be one are there to be seen: told until
  one of them goes.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

from b_domain.entities import Task
from b_domain.ports.repositories.filters import TaskFilter
from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.value_objects.identifiers import TaskId, UserId
from b_domain.value_objects.sync import SyncNote, SyncState
from b_domain.value_objects.task_history import (
    SERIES_ENDS,
    TaskAction,
    TaskHistoryEntry,
)
from c_application.dtos.sync_dtos import UnsettledDTO
from c_application.utils.series import moment, open_occurrences

NOTE_LASTS = timedelta(days=1)
"""How long what a sync did not keep is told."""

SAME_DAY_LASTS = timedelta(days=7)
"""How far back two occurrences on the same slot are looked for."""


async def take_note(
    uow: UnitOfWork,
    touched: Collection[TaskId],
    overruled: Mapping[UUID, str],
    now: datetime,
) -> None:
    """Note what a sync did not keep of what this device did.

    Args:
        uow (UnitOfWork): Where the tasks are.
        touched (Collection[TaskId]): The tasks the sync brought news of.
        overruled (Mapping[UUID, str]): What this device had made of the
            tasks others closed (``MergePlan.overruled``).
        now (datetime): When.
    """
    state: SyncState | None = await uow.sync.state()
    if state is None:
        return
    user_id = UserId(state.account_id)
    lost: list[tuple[UUID, str]] = [
        *overruled.items(),
        *((t.value, SyncNote.ENDED) for t in await _ended_here(uow, touched, state)),
    ]
    notes: list[SyncNote] = [n for n in state.notes if now - n.at < NOTE_LASTS]
    for task_id, what in lost:
        task: Task | None = await uow.tasks.get_by_id(TaskId(task_id), user_id)
        if task is None:
            continue
        note = SyncNote(task_id=task_id, lost=what, stands=task.status.value, at=now)
        # Told already: the first time counts
        if not any(replace(n, at=now) == note for n in notes):
            notes.append(note)
    if tuple(notes) != state.notes:
        await uow.sync.save_state(replace(state, notes=tuple(notes)))


async def _ended_here(
    uow: UnitOfWork, touched: Collection[TaskId], state: SyncState
) -> list[TaskId]:
    """The tasks whose series this device ended with their cancel, and
    another one, closing them too, went on with."""
    user_id = UserId(state.account_id)
    going: dict[TaskId, list[Task]] = await open_occurrences(uow, user_id)
    if not going:
        return []
    closed: dict[TaskId, Task] = {}
    for task_id in touched:
        task: Task | None = await uow.tasks.get_by_id(task_id, user_id)
        if (
            task is not None
            and task.deleted_at is None
            and task.status.is_closed
            and task.series_id in going
        ):
            closed[task_id] = task
    if not closed:
        return []

    history: dict[TaskId, list[TaskHistoryEntry]] = defaultdict(list)
    for entry in await uow.task_history.list_for_tasks(list(closed), user_id):
        history[entry.task_id].append(entry)
    found: list[TaskId] = []
    for task_id, entries in history.items():
        undone: set[UUID | None] = {e.undoes for e in entries}
        reopened: list[datetime] = [
            e.occurred_at
            for e in entries
            if e.action == TaskAction.REOPENED and e.entry_id not in undone
        ]
        if any(
            e.action == TaskAction.CANCELLED
            and e.note == SERIES_ENDS
            and e.device_id == state.device_id
            and e.entry_id not in undone
            and not any(at > e.occurred_at for at in reopened)
            for e in entries
        ) and await _alive(uow, closed[task_id].next_occurrence_id(), user_id):
            found.append(task_id)
    return found


async def find_unsettled(
    uow: UnitOfWork, user_id: UserId, now: datetime
) -> list[UnsettledDTO]:
    """What there is for the user to look at (nothing on a device that does
    not sync)."""
    state: SyncState | None = await uow.sync.state()
    if state is None or state.account_id != user_id.value:
        return []
    going: dict[TaskId, list[Task]] = await open_occurrences(uow, user_id)
    return [
        *await _not_kept(uow, user_id, state, now, going),
        *await _open_twice(uow, user_id, going),
        *await _same_day(uow, user_id, now, going),
    ]


async def _not_kept(
    uow: UnitOfWork,
    user_id: UserId,
    state: SyncState,
    now: datetime,
    going: Mapping[TaskId, list[Task]],
) -> list[UnsettledDTO]:
    """What the last syncs noted, while it still is so."""
    found: list[UnsettledDTO] = []
    fresh: list[SyncNote] = [n for n in state.notes if now - n.at < NOTE_LASTS]
    noted: set[UUID] = {n.task_id for n in fresh}
    # A series that goes on says it all: not the status that was not kept too
    ended: set[UUID] = {n.task_id for n in fresh if n.lost == SyncNote.ENDED}
    for note in fresh:
        task: Task | None = await _alive(uow, TaskId(note.task_id), user_id)
        if task is None:
            continue
        if note.lost == SyncNote.ENDED:
            after: list[Task] = going.get(task.series_id, []) if task.series_id else []
            if after:
                found.append(_unsettled("series_goes_on", task, after[0]))
        elif (
            task.status.value == note.stands
            and note.task_id not in ended
            # A subtask closed with its parent: the parent says it
            and (task.parent_id is None or task.parent_id.value not in noted)
        ):
            found.append(replace(_unsettled("overruled", task), lost=note.lost))
    return found


async def _open_twice(
    uow: UnitOfWork, user_id: UserId, going: Mapping[TaskId, list[Task]]
) -> list[UnsettledDTO]:
    """Series with more than one open occurrence: each but the last one."""
    found: list[UnsettledDTO] = []
    for tasks in going.values():
        for task in tasks[:-1]:
            following: Task | None = await _alive(
                uow, task.next_occurrence_id(), user_id
            )
            found.append(
                replace(
                    _unsettled("open_twice", task, tasks[-1]),
                    followed=following is not None,
                )
            )
    return found


async def _same_day(
    uow: UnitOfWork,
    user_id: UserId,
    now: datetime,
    going: Mapping[TaskId, list[Task]],
) -> list[UnsettledDTO]:
    """Two occurrences of a series on the same slot, lately, made by devices
    that did not know of each other's: all but the one that says most. One
    that follows the other was moved there by the user."""
    since: datetime = now - SAME_DAY_LASTS
    by_series: dict[TaskId, dict[TaskId, Task]] = defaultdict(dict)
    for task in await uow.tasks.list(
        TaskFilter(
            user_id=user_id,
            in_series=True,
            due_after=since - timedelta(days=1),
            limit=10_000,
        )
    ):
        if (
            task.series_id is not None
            and task.parent_id is None
            and len(going.get(task.series_id, [])) < 2
        ):
            by_series[task.series_id][task.id] = task

    found: list[UnsettledDTO] = []
    for series in by_series.values():
        slots: dict[datetime, list[Task]] = defaultdict(list)
        for task in series.values():
            slots[moment(task)].append(task)
        for slot, tasks in slots.items():
            if len(tasks) < 2 or slot < since:
                continue
            kept, *others = sorted(tasks, key=_says_less)
            found += [
                _unsettled("same_day", task, kept)
                for task in others
                if not _follows(series, task, kept) and not _follows(series, kept, task)
            ]
    return found


def _says_less(task: Task) -> tuple[bool, bool, str]:
    """The order to keep them in: done, then open, then the others."""
    return task.completed_at is None, task.status.is_closed, str(task.id)


def _follows(series: Mapping[TaskId, Task], first: Task, second: Task) -> bool:
    """Whether ``second`` came from ``first``, one occurrence after another."""
    task: Task | None = first
    while task is not None:
        if task.id == second.id:
            return True
        task = series.get(task.next_occurrence_id())
    return False


async def _alive(uow: UnitOfWork, task_id: TaskId, user_id: UserId) -> Task | None:
    """The task, unless it was deleted."""
    task: Task | None = await uow.tasks.get_by_id(task_id, user_id)
    return task if task is not None and task.deleted_at is None else None


def _unsettled(kind: str, task: Task, other: Task | None = None) -> UnsettledDTO:
    return UnsettledDTO(
        kind=kind,
        task_id=str(task.id),
        title=str(task.title),
        due=task.due_date.value if task.due_date else None,
        status=task.status.value,
        other_id=str(other.id) if other else None,
        other_due=other.due_date.value if other and other.due_date else None,
        other_status=other.status.value if other else None,
    )
