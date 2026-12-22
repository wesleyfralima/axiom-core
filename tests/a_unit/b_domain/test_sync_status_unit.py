"""How a task stands, merged between devices in any order."""

import itertools
import random
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from a_core.exceptions import ValidationException
from b_domain.services.sync_merge import RowChange, plan_merge
from b_domain.value_objects.sync import (
    CREATED,
    CREATED_LAST,
    FieldKey,
    Hlc,
    SyncEntity,
    SyncOperation,
)
from b_domain.value_objects.sync_status import STATUS, Standing, SyncStatus

pytestmark = pytest.mark.unit

MINT = UUID("11111111111111111111111111111111")
PHONE = UUID("22222222222222222222222222222222")
WORK = UUID("33333333333333333333333333333333")
NOW_MS = int(datetime(2026, 12, 22, 12, 0, tzinfo=UTC).timestamp() * 1000)
TASK = SyncEntity.TASK

OPEN = Standing(status="pending")
STARTED = Standing(status="in_progress")
REOPENED = Standing(status="reopened")
CANCELLED = Standing(status="cancelled")


def _at(ms: int, device: UUID = MINT) -> Hlc:
    return Hlc(wall_ms=NOW_MS + ms, counter=0, device_id=device.hex)


def _done(when: str = "2026-12-22T12:00:00+00:00", took: int | None = None) -> Standing:
    return Standing(status="done", completed_at=when, took_minutes=took)


START = SyncStatus.of(OPEN, _at(0), made=True)


@pytest.mark.parametrize(("done_at", "cancelled_at"), [(1, 2), (2, 1)])
def test_a_done_wins_over_a_cancel_whichever_came_later(
    done_at: int, cancelled_at: int
) -> None:
    done = START.change(_done(took=15), _at(done_at, PHONE))
    cancelled = START.change(CANCELLED, _at(cancelled_at, MINT))

    assert done.merge(cancelled) == cancelled.merge(done)
    # Whole: never cancelled with the moment of a completion
    assert done.merge(cancelled).standing == _done(took=15)


def test_a_closing_wins_over_a_start_that_did_not_know_it() -> None:
    cancelled = START.change(CANCELLED, _at(1, MINT))
    started = START.change(STARTED, _at(5, PHONE))

    assert cancelled.merge(started).standing == CANCELLED


def test_a_reopen_takes_back_what_it_knew() -> None:
    done = START.change(_done(), _at(1))
    reopened = done.change(REOPENED, _at(2))
    cancelled = reopened.change(CANCELLED, _at(3))

    assert done.merge(reopened).standing == REOPENED
    # Cancelled knowing it had been done and reopened: a cancel it is
    assert done.merge(cancelled).standing == CANCELLED


def test_a_reopen_does_not_take_back_a_done_it_did_not_know() -> None:
    mint = START.change(CANCELLED, _at(1, MINT)).change(OPEN, _at(9, MINT))
    phone = START.change(_done(), _at(5, PHONE))

    both = mint.merge(phone)

    assert both.standing == _done()
    # Undone once both are known, it is open for everybody
    assert phone.merge(both.change(OPEN, _at(10, PHONE))).standing == OPEN


def test_the_status_it_was_made_with_never_wins() -> None:
    started = START.change(STARTED, _at(1, MINT))
    made_again = SyncStatus.of(OPEN, _at(9, PHONE), made=True)

    assert started.merge(made_again).standing == STARTED
    assert made_again.merge(started).standing == STARTED


def test_it_travels_as_json_and_back() -> None:
    status = (
        START.change(_done(), _at(1))
        .change(REOPENED, _at(2))
        .change(_done(took=5), _at(3))
    )

    assert SyncStatus.from_json(status.to_json()) == status
    assert SyncStatus.from_json(SyncStatus.of(CANCELLED, _at(1)).to_json()).standing


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"open": ["pending"], "closed": {}, "taken_back": [], "apart": None},
        {
            "open": None,
            "closed": {"x": ["done", None, None]},
            "taken_back": [],
            "apart": None,
        },
        {"open": ["nope", None, None, str(_at(0)), False], "closed": {}},
    ],
)
def test_what_is_not_a_status_is_refused(data: dict[str, Any]) -> None:
    with pytest.raises(ValidationException):
        SyncStatus.from_json(data)


def test_nothing_known_stands_nowhere() -> None:
    with pytest.raises(ValidationException):
        _ = SyncStatus().standing


def test_the_parts_older_versions_sent_apart_are_the_last_writers() -> None:
    when = "2026-12-22T12:00:00+00:00"
    done = START.change_apart(
        {"status": "done", "completed_at": when},
        {"status": _at(1), "completed_at": _at(2)},
    )
    # The rest of the closing came in the next page
    took = done.change_apart({"took_minutes": 20}, {"took_minutes": _at(3)})

    assert took.standing == _done(when, 20)
    # The closing keeps the clock of its status, as on the device it was made
    assert list(took.closings) == [_at(1)]
    late = took.change_apart({"status": "pending"}, {"status": _at(0, PHONE)})
    assert late == took
    paused = START.change(STARTED, _at(4)).change_apart(
        {"status": "paused"}, {"status": _at(5)}
    )
    assert paused.standing.status == "paused"


def test_an_older_versions_change_does_not_erase_a_done_made_since() -> None:
    when = "2026-12-22T12:00:00+00:00"
    done_apart = (
        {"status": "done", "completed_at": when},
        {"status": _at(1, PHONE), "completed_at": _at(2, PHONE)},
    )
    cancelled = START.change(CANCELLED, _at(9))

    # The done was waiting on a device updated since, the cancel is new
    here = cancelled.change_apart(*done_apart)
    there = START.change_apart(*done_apart).merge(cancelled)

    assert here == there
    assert here.standing == _done(when)
    # Between two of the older versions, the last writer won: it still does
    cancel_apart = ({"status": "cancelled"}, {"status": _at(5)})
    both = START.change_apart(*done_apart).change_apart(*cancel_apart)
    other_way = START.change_apart(*cancel_apart).change_apart(*done_apart)
    assert both.standing.status == other_way.standing.status == "cancelled"


@pytest.mark.parametrize("seed", range(40))
def test_any_order_ends_the_same(seed: int) -> None:
    """Three devices change a task, each knowing only some of the others."""
    rng = random.Random(seed)
    devices = {MINT: START, PHONE: START, WORK: START}
    said: list[SyncStatus] = [START]
    for n in range(1, 13):
        device = rng.choice(list(devices))
        if rng.random() < 0.4:
            devices[device] = devices[device].merge(rng.choice(said))
        standing = rng.choice([OPEN, STARTED, REOPENED, CANCELLED, _done(took=n)])
        devices[device] = devices[device].change(standing, _at(n, device))
        said.append(devices[device])

    ends = set()
    for _ in range(6):
        rng.shuffle(said)
        end = said[0]
        for status in said[1:]:
            end = end.merge(status)
        ends.add(str(end.to_json()))
        assert end.merge(end) == end
    assert len(ends) == 1


# ------------------------------------------------------------ in the merge


class _Device:
    """A device's one task, applying plans as a database would."""

    def __init__(self) -> None:
        self.clocks: dict[FieldKey, Hlc] = {}
        self.row: dict[str, Any] = {}
        self.status: SyncStatus | None = None

    def take(self, *ops: SyncOperation) -> int:
        known = {ops[0].entity_id: self.status} if self.status else {}
        plan = plan_merge(ops, self.clocks, known)
        for row in plan.rows:
            self._apply(row, plan.clocks)
        self.clocks.update(plan.clocks)
        return len(plan.dropped)

    def _apply(self, row: RowChange, clocks: dict[FieldKey, Hlc]) -> None:
        fields = dict(row.create if row.create is not None else row.fields)
        value = fields.pop(STATUS, None)
        if isinstance(value, dict):
            self.status = SyncStatus.from_json(value)
        elif value is not None:
            key = FieldKey(entity=TASK, entity_id=row.entity_id, field=STATUS)
            self.status = SyncStatus.of(
                Standing(
                    status=value,
                    completed_at=fields.pop("completed_at", None),
                    took_minutes=fields.pop("took_minutes", None),
                ),
                clocks[key],
                made=clocks[key]
                == clocks.get(
                    _key(row.entity_id, CREATED_LAST),
                    clocks.get(_key(row.entity_id, CREATED)),
                ),
            )
        self.row.update(fields)


def _key(task: UUID, name: str) -> FieldKey:
    return FieldKey(entity=TASK, entity_id=task, field=name)


def _op(task: UUID, name: str, value: Any, hlc: Hlc) -> SyncOperation:
    return SyncOperation(entity=TASK, entity_id=task, field=name, value=value, hlc=hlc)


def _made(task: UUID, title: str, hlc: Hlc, **more: Any) -> SyncOperation:
    fields = {"title": title, "deleted_at": None, "status": "pending"} | more
    return SyncOperation.created(hlc, TASK, task, fields)


def test_a_next_occurrence_made_again_erases_nothing_in_any_order() -> None:
    """The Mint made the next one, renamed it and did it; the phone, offline,
    made the same one later."""
    task = uuid4()
    mint = SyncStatus.of(OPEN, _at(1), made=True).change(_done(), _at(3))
    ops = [
        _made(task, "Study", _at(1), completed_at=None),
        _op(task, "title", "Study law", _at(2)),
        _op(task, STATUS, mint.to_json(), _at(3)),
        _made(task, "Study", _at(9, PHONE), completed_at=None),
    ]

    # An edit never comes before the row it changes: each device sends its
    # creation first
    orders = [o for o in itertools.permutations(ops) if o.index(ops[0]) == 0]
    orders += [(ops[3], ops[0], ops[1], ops[2]), (ops[3], ops[0], ops[2], ops[1])]
    for order in orders:
        for size in (1, 2, 4):
            device = _Device()
            for start in range(0, len(order), size):
                device.take(*order[start : start + size])
            assert device.row["title"] == "Study law"
            assert device.status is not None
            assert device.status.standing == _done()
            assert device.clocks[_key(task, CREATED)] == _at(1)
            assert device.clocks[_key(task, CREATED_LAST)] == _at(9, PHONE)


def test_a_new_row_in_one_batch_is_as_one_in_many() -> None:
    """What an older version wrote, replayed by a new device."""
    task = uuid4()
    when = "2026-12-22T12:00:00+00:00"
    ops = [
        _made(task, "Study", _at(1), completed_at=None, took_minutes=None),
        _op(task, STATUS, "done", _at(2)),
        _op(task, "completed_at", when, _at(3)),
        _op(task, "took_minutes", 25, _at(4)),
    ]
    whole, apart = _Device(), _Device()

    whole.take(*ops)
    for op in ops:
        apart.take(op)

    for device in (whole, apart):
        assert device.status is not None
        assert device.status.standing == _done(when, 25)
        assert list(device.status.closings) == [_at(2)]


def test_what_says_nothing_new_is_dropped() -> None:
    task = uuid4()
    device = _Device()
    done = SyncStatus.of(OPEN, _at(1), made=True).change(_done(), _at(2))
    op = _op(task, STATUS, done.to_json(), _at(2))

    assert device.take(_made(task, "Study", _at(1)), op) == 0
    assert device.take(op) == 1


_DONE_THERE = START.change(_done(), _at(5, PHONE))
_CANCELLED_THERE = START.change(CANCELLED, _at(5, PHONE))
_CANCELLED_HERE = START.change(CANCELLED, _at(9))
_REOPENED_HERE = START.change(_done(), _at(1)).change(REOPENED, _at(2))


@pytest.mark.parametrize(
    ("before", "theirs", "lost"),
    [
        pytest.param(_CANCELLED_HERE, _DONE_THERE, "cancelled", id="done-wins"),
        pytest.param(_REOPENED_HERE, _DONE_THERE, "reopened", id="reopened"),
        pytest.param(_CANCELLED_HERE, _CANCELLED_THERE, None, id="same-end"),
        pytest.param(START.change(_done(), _at(9)), _DONE_THERE, None, id="both-done"),
        pytest.param(START, _DONE_THERE, None, id="just-done-there"),
        pytest.param(START.change(STARTED, _at(9)), _DONE_THERE, None, id="working"),
        pytest.param(
            _CANCELLED_HERE,
            _CANCELLED_HERE.change(_done(), _at(12, PHONE)),
            None,
            id="there-knew-the-cancel",
        ),
        pytest.param(
            _REOPENED_HERE,
            _REOPENED_HERE.change(CANCELLED, _at(12, PHONE)),
            None,
            id="there-knew-the-reopening",
        ),
        pytest.param(
            START.change(CANCELLED, _at(4, WORK)), _DONE_THERE, None, id="not-mine"
        ),
    ],
)
def test_what_a_merge_did_not_keep_of_this_devices(
    before: SyncStatus, theirs: SyncStatus, lost: str | None
) -> None:
    assert before.merge(theirs).overruled(before, [theirs], MINT.hex) == lost


def test_a_plan_says_what_it_overruled() -> None:
    task = uuid4()
    op = _op(task, STATUS, _DONE_THERE.to_json(), _at(5, PHONE))
    known = {FieldKey(entity=TASK, entity_id=task, field=CREATED): _at(0)}

    plan = plan_merge([op], known, {task: _CANCELLED_HERE}, MINT)

    assert plan.overruled == {task: "cancelled"}
    assert plan_merge([op], known, {task: _CANCELLED_HERE}).overruled == {}
