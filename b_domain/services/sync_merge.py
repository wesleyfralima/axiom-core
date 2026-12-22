"""The sync rule: which operations from other devices a device applies.

The same rule runs on every device, so all of them end with the same data:

- **The last writer wins, field by field.** For each field of a row the
  operation with the latest clock wins; one older than the clock the device
  keeps for that field is dropped. A title changed on one device and a due
  date on the other both stay.
- **A new row** takes every field from the batch that creates it. Created
  twice (the same ID on two devices), the second creation is an edit of each
  of its fields, by the same rule. For a task — its next occurrence, made by
  two devices on their own — the second creation never wins over an edit,
  whatever their clocks: what happened to it here is not erased because the
  other device made it later.
- **How a task stands** (status, completion, time taken) is not the last
  writer's: a done wins over a cancel (``SyncStatus``).
- **A deletion is final**: once a row is deleted, every later change to it is
  dropped. (A task's delete is not one of these: it is its ``deleted_at``
  field, so a restore can win over it.)
- The same operation received twice changes nothing: its clock does not beat
  itself.

``plan_merge`` only decides; the caller applies the plan to its data and keeps
the plan's clocks, in the same transaction.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from b_domain.value_objects.sync import (
    CREATED,
    CREATED_LAST,
    DELETED,
    FieldKey,
    Hlc,
    SyncEntity,
    SyncOperation,
)
from b_domain.value_objects.sync_status import (
    STATUS,
    STATUS_PARTS,
    Standing,
    SyncStatus,
)


@dataclass(frozen=True, kw_only=True)
class RowChange:
    """What to do to one row.

    Attributes:
        entity (SyncEntity): The kind of row.
        entity_id (UUID): The row.
        create (dict[str, Any] | None): For a new row, every field.
        fields (dict[str, Any]): For an existing row, the fields to change.
        delete (bool): Delete the row (any other change is left out).
    """

    entity: SyncEntity
    entity_id: UUID
    create: dict[str, Any] | None = None
    fields: dict[str, Any] = field(default_factory=dict)
    delete: bool = False


@dataclass(frozen=True, kw_only=True)
class MergePlan:
    """The outcome of a batch of operations.

    Attributes:
        rows (list[RowChange]): The changes, in the order to apply them: a
            row after the rows it points to (``SyncEntity.rank``), then by
            clock.
        clocks (dict[FieldKey, Hlc]): The clocks to keep from now on, for the
            fields that changed (and ``CREATED``/``DELETED`` of a row).
        dropped (list[SyncOperation]): The operations that lost, or arrived
            again.
        latest (Hlc | None): The latest clock of the batch, for the device's
            own clock to move past it (``Hlc.receive``).
        overruled (dict[UUID, str]): The tasks this device had closed or
            opened again without knowing what others did, and theirs stands:
            what this one had made of each (``SyncStatus.overruled``).
    """

    rows: list[RowChange] = field(default_factory=list)
    clocks: dict[FieldKey, Hlc] = field(default_factory=dict)
    dropped: list[SyncOperation] = field(default_factory=list)
    latest: Hlc | None = None
    overruled: dict[UUID, str] = field(default_factory=dict)


type _RowKey = tuple[SyncEntity, UUID]


def plan_merge(
    incoming: Iterable[SyncOperation],
    known: Mapping[FieldKey, Hlc],
    statuses: Mapping[UUID, SyncStatus] | None = None,
    device_id: UUID | None = None,
) -> MergePlan:
    """Decide what a batch of operations changes.

    Args:
        incoming (Iterable[SyncOperation]): Operations from other devices, in
            any order.
        known (Mapping[FieldKey, Hlc]): The clocks the device keeps, for (at
            least) the rows in the batch.
        statuses (Mapping[UUID, SyncStatus] | None): How the tasks in the
            batch the device already has stand.
        device_id (UUID | None): This device, to say what it made that does
            not stand (None: not said).

    Returns:
        MergePlan: The changes to apply and the clocks to keep.
    """
    by_row: dict[_RowKey, list[SyncOperation]] = defaultdict(list)
    seen: set[UUID] = set()
    dropped: list[SyncOperation] = []
    for op in incoming:
        if op.op_id in seen:
            dropped.append(op)
            continue
        seen.add(op.op_id)
        by_row[(op.entity, op.entity_id)].append(op)

    planned: list[tuple[int, Hlc, RowChange]] = []
    clocks: dict[FieldKey, Hlc] = {}
    for (entity, entity_id), ops in by_row.items():
        used: set[UUID] = set()
        change: RowChange | None = _plan_row(
            entity, entity_id, ops, known, (statuses or {}).get(entity_id), clocks, used
        )
        used |= _used_ops(ops, entity, entity_id, clocks)
        dropped.extend(op for op in ops if op.op_id not in used)
        if change is not None:
            planned.append((entity.rank, min(op.hlc for op in ops), change))

    overruled: dict[UUID, str] = {}
    for _, _, change in planned:
        before: SyncStatus | None = (statuses or {}).get(change.entity_id)
        if (
            device_id is None
            or before is None
            or change.entity is not SyncEntity.TASK
            or STATUS not in change.fields
        ):
            continue
        lost: str | None = SyncStatus.from_json(change.fields[STATUS]).overruled(
            before,
            [
                SyncStatus.from_json(op.value)
                for op in by_row[(change.entity, change.entity_id)]
                if _is_whole_status(op)
            ],
            device_id.hex,
        )
        if lost is not None:
            overruled[change.entity_id] = lost

    planned.sort(key=lambda p: (p[0], p[1]))
    return MergePlan(
        rows=[change for _, _, change in planned],
        clocks=clocks,
        dropped=dropped,
        latest=max((op.hlc for ops in by_row.values() for op in ops), default=None),
        overruled=overruled,
    )


def _plan_row(
    entity: SyncEntity,
    entity_id: UUID,
    ops: list[SyncOperation],
    known: Mapping[FieldKey, Hlc],
    status: SyncStatus | None,
    clocks: dict[FieldKey, Hlc],
    used: set[UUID],
) -> RowChange | None:
    """What the batch does to one row; its winning clocks go into ``clocks``,
    the operations that changed how a task stands into ``used``."""

    def key(name: str) -> FieldKey:
        return FieldKey(entity=entity, entity_id=entity_id, field=name)

    if key(DELETED) in known:
        return None

    deletions: list[SyncOperation] = [op for op in ops if op.field == DELETED]
    if deletions:
        clocks[key(DELETED)] = min(op.hlc for op in deletions)
        return RowChange(entity=entity, entity_id=entity_id, delete=True)

    creations: list[SyncOperation] = [op for op in ops if op.field == CREATED]
    is_new: bool = bool(creations) and key(CREATED) not in known
    # Only a task's creation gives way to its edits: the others are made twice
    # only when the user made them twice (a saved view of the same name)
    gives_way: bool = entity is SyncEntity.TASK

    # The latest value of each field in the batch, a creation's fields
    # included; the first part says whether it is an edit
    latest: dict[str, tuple[bool, Hlc, Any]] = {}
    for op in ops:
        if entity is SyncEntity.TASK and _is_whole_status(op):
            continue
        made: bool = op.field == CREATED
        pairs: Iterable[tuple[str, Any]] = (
            op.value.items() if made else ((op.field, op.value),)
        )
        for name, value in pairs:
            if (
                name not in latest
                or (not made or not gives_way, op.hlc) > (latest[name][:2])
            ):
                latest[name] = (not made or not gives_way, op.hlc, value)

    # The last creation the device knows: a field with its clock was never
    # edited since
    made_at: Hlc | None = known.get(key(CREATED_LAST), known.get(key(CREATED)))
    if creations:
        first: Hlc = min(op.hlc for op in creations)
        last: Hlc = max(op.hlc for op in creations)
        held: Hlc | None = known.get(key(CREATED))
        if held is None or first < held:
            clocks[key(CREATED)] = first
        # Kept only when it is not the first one: made by two devices
        newest: Hlc = max(last, made_at or last)
        if gives_way and newest != known.get(
            key(CREATED_LAST), min(first, held or first)
        ):
            clocks[key(CREATED_LAST)] = newest

    whole: SyncStatus | None = (
        _plan_status(ops, latest, status, is_new, used)
        if entity is SyncEntity.TASK
        else None
    )
    if whole is not None:
        # The parts go inside it
        for name in STATUS_PARTS:
            latest.pop(name, None)
        clocks[key(STATUS)] = whole.latest

    if is_new:
        create: dict[str, Any] = {name: value for name, (_, _, value) in latest.items()}
        for name, (_, hlc, _) in latest.items():
            clocks[key(name)] = hlc
        if whole is not None:
            create[STATUS] = whole.to_json()
        return RowChange(entity=entity, entity_id=entity_id, create=create)

    fields: dict[str, Any] = {}
    for name, (is_edit, hlc, value) in latest.items():
        if status is not None and name in STATUS_PARTS:
            continue
        mine: Hlc | None = known.get(key(name))
        if mine is None or (is_edit, hlc) > (
            not gives_way or mine != made_at,
            mine,
        ):
            clocks[key(name)] = hlc
            fields[name] = value
    if whole is not None:
        fields[STATUS] = whole.to_json()
    if not fields:
        return None
    return RowChange(entity=entity, entity_id=entity_id, fields=fields)


def _is_whole_status(op: SyncOperation) -> bool:
    """An operation with how a task stands, whole (before 0.46.0, each part
    was an operation)."""
    return op.field == STATUS and isinstance(op.value, dict)


def _plan_status(
    ops: list[SyncOperation],
    latest: Mapping[str, tuple[bool, Hlc, Any]],
    status: SyncStatus | None,
    is_new: bool,
    used: set[UUID],
) -> SyncStatus | None:
    """How a task stands after the batch, when that changed; the operations
    that changed it go into ``used``.

    A new row whose status came in parts only stays in parts (None).
    """
    whole: list[SyncOperation] = [op for op in ops if _is_whole_status(op)]
    apart: dict[str, tuple[bool, Hlc, Any]] = {
        name: latest[name] for name in STATUS_PARTS if name in latest
    }
    before: SyncStatus | None = status
    if status is None:
        if not whole:
            return None
        if is_new and STATUS in apart:
            is_edit, hlc, _ = apart[STATUS]
            status = SyncStatus.of(
                Standing(**{name: value for name, (_, _, value) in apart.items()}),
                hlc,
                made=not is_edit,
            )
    else:
        for op in ops:
            if op.field == CREATED and STATUS in op.value:
                made = SyncStatus.of(
                    Standing(**{n: op.value[n] for n in STATUS_PARTS if n in op.value}),
                    op.hlc,
                    made=True,
                )
                status = _joined(status, made, op, used)
        edits: dict[str, SyncOperation] = {}
        for op in ops:
            if op.field in STATUS_PARTS and not _is_whole_status(op):
                if op.field not in edits or op.hlc > edits[op.field].hlc:
                    edits[op.field] = op
        if edits:
            after: SyncStatus = status.change_apart(
                {name: op.value for name, op in edits.items()},
                {name: op.hlc for name, op in edits.items()},
            )
            if after != status:
                used |= {op.op_id for op in edits.values()}
                status = after
    for op in whole:
        theirs = SyncStatus.from_json(op.value)
        status = theirs if status is None else _joined(status, theirs, op, used)
        if before is None:
            used.add(op.op_id)
    return None if status == before else status


def _joined(
    mine: SyncStatus, theirs: SyncStatus, op: SyncOperation, used: set[UUID]
) -> SyncStatus:
    """Both together; ``op`` was used when it said something new."""
    both: SyncStatus = mine.merge(theirs)
    if both != mine:
        used.add(op.op_id)
    return both


def _used_ops(
    ops: list[SyncOperation],
    entity: SyncEntity,
    entity_id: UUID,
    clocks: Mapping[FieldKey, Hlc],
) -> set[UUID]:
    """The operations whose clock won a field (or the row's creation or
    deletion) — the rest were dropped."""
    used: set[UUID] = set()
    for op in ops:
        names: Iterable[str] = (
            (CREATED, *op.value) if op.field == CREATED else (op.field,)
        )
        for name in names:
            won: Hlc | None = clocks.get(
                FieldKey(entity=entity, entity_id=entity_id, field=name)
            )
            if won == op.hlc:
                used.add(op.op_id)
                break
    return used
