"""The relay: what fails waits to be tried again, and what a log says of it."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from a_core import DomainEvent, UniqueId, ValidationException
from b_domain.entities.outbox_event import OutboxEvent
from b_domain.ports.event_bus import EventBus
from b_domain.services.outbox_relay_service import OutboxRelayService
from tests.conftest import FakeUnitOfWork


@dataclass(frozen=True, kw_only=True)
class OneThingHappened(DomainEvent):
    """An event with nothing in it."""


class Bus(EventBus):
    """Whoever listens to it fails."""

    def __init__(self, error: Exception) -> None:
        self._error = error

    def subscribe(self, *args: object, **kwargs: object) -> None:
        raise NotImplementedError

    async def publish(self, event: DomainEvent) -> None:
        raise self._error

    async def publish_many(self, events: Sequence[DomainEvent]) -> None:
        raise self._error

    async def trigger_relay(self) -> None:
        raise self._error


@pytest.mark.parametrize(
    ("error", "said", "not_said"),
    [
        (ValidationException("'Call my lawyer' is a subtask."), "Validation", "lawyer"),
        (RuntimeError("the disk is full"), "the disk is full", "Validation"),
    ],
)
async def test_a_failure_waits_and_the_log_has_no_words_of_the_user(
    error: Exception, said: str, not_said: str, caplog: pytest.LogCaptureFixture
) -> None:
    uow = FakeUnitOfWork()
    entry = OutboxEvent(
        id=UniqueId(),
        event_id=UniqueId(),
        event_name="OneThingHappened",
        event_version=1,
        payload={},
        occurred_at=datetime.now(UTC),
    )
    uow.outbox_repo.events.append(entry)
    relay = OutboxRelayService(
        lambda trigger_relay=True: uow,
        Bus(error),
        {"OneThingHappened": OneThingHappened},
    )

    with caplog.at_level(logging.ERROR):
        assert await relay.relay_pending_events() == 0

    assert (entry.is_processed, entry.retry_count) == (False, 1)
    assert entry.last_error == str(error)
    assert entry.scheduled_for > datetime.now(UTC)
    assert said in caplog.text
    assert not_said not in caplog.text
