from dataclasses import replace
from datetime import UTC, datetime, timedelta
from logging import Logger, getLogger
from typing import TypeVar

from a_core import DomainEvent, DomainException
from b_domain.entities.outbox_event import OutboxEvent
from b_domain.ports.event_bus import EventBus
from b_domain.ports.unit_of_work import UowFactoryType

logger: Logger = getLogger(__name__)

E = TypeVar("E", bound=DomainEvent)


class OutboxRelayService:
    """Domain service responsible for dispatching Outbox events to the EventBus.

    This service orchestrates the reliable delivery of domain events
    stored in the Outbox. It supports rehydration of events, publishing
    via the EventBus, and retry logic with exponential backoff.

    The pending events are read in one unit of work and marked in another:
    while they are published none is open, for each handler opens its own —
    and a unit of work may hold the database (SQLite) until it ends.
    """

    def __init__(
        self,
        uow_factory: UowFactoryType,
        event_bus: EventBus,
        event_registry: dict[str, type[E]],
    ):
        """Initialize the relay service.

        Args:
            uow_factory (UowFactoryType): Opens the units of work the entries are
                read and marked in (they trigger no other relay).
            event_bus (EventBus): Outbound port for publishing domain events.
            event_registry (Dict[str, Type[E]]): Registry mapping event names
                to DomainEvent classes (used for rehydration).
        """
        self._uow_factory = uow_factory
        self.event_bus = event_bus
        self.event_registry = event_registry

    async def relay_pending_events(self, limit: int = 50) -> int:
        """Fetch and publish pending Outbox events.

        Steps:
            1. Retrieve unprocessed events that are scheduled for dispatch.
            2. Rehydrate payloads into DomainEvent instances.
            3. Publish events via the EventBus.
            4. Mark successful events as processed.
            5. Apply retry logic for failures.

        Args:
            limit (int, optional): Maximum number of events to process. Defaults to 50.

        Returns:
            int: Total number of successfully processed events.
        """

        async with self._uow_factory(trigger_relay=False) as uow:
            pending_entries: list[OutboxEvent] = await uow.outbox_repo.get_unprocessed(
                limit=limit
            )
        if not pending_entries:
            return 0
        processed_count: int = 0

        for entry in pending_entries:
            try:
                # Rehydrate payload into a DomainEvent instance
                domain_event: DomainEvent = self._rehydrate(entry)

                # Publish via EventBus
                await self.event_bus.publish(domain_event)

                # Mark success
                entry.processed_at = datetime.now(UTC)
                processed_count += 1

            except Exception as e:
                # Apply retry logic with exponential backoff
                self._handle_failure(entry, str(e))
                # A refusal's words are for the user and may name a task: a
                # log only has its kind (the entry keeps the words)
                refused: bool = isinstance(e, DomainException)
                logger.error(
                    f"Failed to dispatch event {entry.event_name} "
                    f"with ID {entry.event_id}: {type(e).__name__ if refused else e}",
                    exc_info=not refused,
                )

        # Persist the updated states (success or failure)
        async with self._uow_factory(trigger_relay=False) as uow:
            for entry in pending_entries:
                await uow.outbox_repo.update(entry)

        return processed_count

    def _rehydrate(self, entry: OutboxEvent) -> DomainEvent:
        """Convert an Outbox entry back into a DomainEvent instance.

        Args:
            entry (OutboxEvent): The Outbox entry to rehydrate.

        Returns:
            DomainEvent: The reconstructed domain event.

        Raises:
            ValueError: If the event class cannot be found in the registry.
        """

        event_class: type[DomainEvent] | None = self.event_registry.get(
            entry.event_name, None
        )
        if not event_class:
            raise ValueError(f"Event class not found in registry: {entry.event_name}")

        event: DomainEvent = event_class.from_dict(entry.payload)

        return replace(
            event,
            id=entry.event_id,
            occurred_at=entry.occurred_at,
            correlation_id=entry.correlation_id,
        )

    @staticmethod
    def _handle_failure(entry: OutboxEvent, error_message: str) -> None:
        """Apply exponential backoff scheduling after a failure.

        Args:
            entry (OutboxEvent): The failed Outbox event.
            error_message (str): Error message describing the failure.
        """

        entry.retry_count += 1
        entry.last_error = error_message

        # Exponential backoff strategy:
        # 1st retry = 1min, 2nd = 2min, 3rd = 4min, etc.
        wait_minutes: int = entry.retry_count**2
        entry.scheduled_for = datetime.now(UTC) + timedelta(minutes=wait_minutes)
