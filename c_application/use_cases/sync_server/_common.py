from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from uuid import UUID

from a_core.exceptions import ValidationException
from b_domain.exceptions.sync import (
    DeviceNotAllowedError,
    SessionEndedError,
    UpdateRequiredError,
)
from b_domain.ports.providers import ClockProvider
from b_domain.ports.sync_server_store import SyncServerStore
from b_domain.value_objects.app_version import AppVersion
from b_domain.value_objects.sync_server import (
    SyncDevice,
    secret_hash,
)
from c_application.dtos.sync_server_dtos import ServerDeviceOutputDTO

MAX_BATCH: int = 1000
"""The most operations a push takes, or a pull returns."""

MAX_CLOCK_AHEAD: timedelta = timedelta(days=1)
"""How far ahead of the server's time a device's clock may run: more, and
its changes would win over everything for as long."""

USERNAME: re.Pattern[str] = re.compile(r"[A-Za-z0-9._-]{3,32}")
EMAIL: re.Pattern[str] = re.compile(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+")
MOST_EMAIL: int = 255
MIN_PASSWORD: int = 8


class SyncServerUseCase[TRequest, TResponse](ABC):
    """A use case of the sync server."""

    def __init__(self, store: SyncServerStore, clock: ClockProvider):
        self.store = store
        self.clock = clock

    @abstractmethod
    async def execute(self, request: TRequest) -> TResponse:
        """Run it."""

    async def _caller(self, token: str) -> SyncDevice:
        """The device or the browser a token belongs to.

        Raises:
            DeviceNotAllowedError: If the token is unknown or revoked.
            SessionEndedError: If it is a browser's, unused for too long.
        """
        device: SyncDevice | None = await self.store.device_by_token(secret_hash(token))
        if device is None or device.revoked_at is not None:
            raise DeviceNotAllowedError()
        if device.has_ended(self.clock.now()):
            raise SessionEndedError()
        return device

    async def _device(self, token: str) -> SyncDevice:
        """The device a token belongs to: one that syncs, not a browser.

        Raises:
            DeviceNotAllowedError: If the token is unknown, revoked or a
                browser's.
        """
        device: SyncDevice = await self._caller(token)
        if device.web:
            raise DeviceNotAllowedError()
        return device

    async def _browser(self, token: str) -> SyncDevice:
        """The browser a token belongs to: one logged in, not a device.

        Raises:
            DeviceNotAllowedError: If the token is unknown, revoked or a
                syncing device's.
            SessionEndedError: If it was not used for too long.
        """
        session: SyncDevice = await self._caller(token)
        if not session.web:
            raise DeviceNotAllowedError()
        return session

    async def _same_version(self, device: SyncDevice, app_version: str | None) -> None:
        """Note the version a device runs, and refuse it when another device
        of its account runs a newer series (every device runs the same
        ``major.minor``; fixes may differ). A device that says no version is
        older than any that does; while none says one, nothing is refused.

        Raises:
            UpdateRequiredError: If the device is behind.
        """
        await self.store.seen(device.device_id, self.clock.now(), app_version)
        newest: AppVersion | None = await newest_version(
            self.store, device.account_id, app_version
        )
        this: AppVersion | None = AppVersion.parse(app_version)
        if newest is not None and (this is None or this.is_behind(newest)):
            raise UpdateRequiredError(str(newest), app_version)


async def newest_version(
    store: SyncServerStore, account_id: UUID, app_version: str | None = None
) -> AppVersion | None:
    """The newest version among an account's devices still allowed (and
    ``app_version``, one about to join)."""
    known: list[AppVersion] = [
        version
        for d in await store.devices(account_id)
        if d.revoked_at is None
        and (version := AppVersion.parse(d.app_version)) is not None
    ]
    joining: AppVersion | None = AppVersion.parse(app_version)
    if joining is not None:
        known.append(joining)
    return max(known, default=None)


def checked_username(username: str) -> str:
    """A username an account may have.

    Raises:
        ValidationException: If it is not one.
    """
    username = username.strip()
    if not USERNAME.fullmatch(username):
        raise ValidationException(
            "A username has 3 to 32 letters, digits, dots, dashes or underscores."
        )
    return username


def checked_email(email: str) -> str:
    """An e-mail address.

    Raises:
        ValidationException: If it does not look like one.
    """
    email = email.strip()
    if len(email) > MOST_EMAIL or not EMAIL.fullmatch(email):
        raise ValidationException("That is not an e-mail address.")
    return email


def checked_password(password: str) -> str:
    """A password an account may have.

    Raises:
        ValidationException: If it is too short.
    """
    if len(password) < MIN_PASSWORD:
        raise ValidationException(f"A password has at least {MIN_PASSWORD} characters.")
    return password


def parse_uuid(text: str, what: str) -> UUID:
    """A UUID from text.

    Raises:
        ValidationException: If it is not one.
    """
    try:
        return UUID(text)
    except (ValueError, AttributeError, TypeError) as e:
        raise ValidationException(f"Not a valid {what}: {text!r}.") from e


def device_output(device: SyncDevice, now: datetime) -> ServerDeviceOutputDTO:
    """A device to show; a browser's session that ended counts as revoked."""
    return ServerDeviceOutputDTO(
        device_id=str(device.device_id),
        name=device.name,
        joined_at=device.joined_at.isoformat(),
        last_seen_at=device.last_seen_at.isoformat() if device.last_seen_at else None,
        revoked=device.revoked_at is not None or device.has_ended(now),
        app_version=device.app_version,
        web=device.web,
    )
