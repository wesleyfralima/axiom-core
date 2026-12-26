"""What the sync server keeps: invites, accounts, devices and the log."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from b_domain.value_objects.sync import SyncOperation
from b_domain.value_objects.sync_server import (
    LoginAttempt,
    OneTimePassword,
    SignUp,
    SyncAccount,
    SyncDevice,
)


class SyncServerStore(ABC):
    """The server's storage. Each call is a transaction of its own.

    The log is one sequence for the whole server, increasing: an account's
    operations, in the order they arrived, are the ones with its ID — a
    device's cursor is the last sequence it pulled.
    """

    @abstractmethod
    async def add_invite(self, code_hash: str, now: datetime) -> None:
        """Keep a new invite (its code, hashed)."""

    @abstractmethod
    async def invite_is_open(self, code_hash: str) -> bool:
        """Whether an invite exists and was not used."""

    @abstractmethod
    async def create_account(
        self, account: SyncAccount, invite_hash: str | None
    ) -> bool:
        """Create an account and use up its invite, together; with None, it
        needs none.

        Returns:
            bool: False when the invite was used, or the username taken,
            meanwhile (nothing is created).
        """

    @abstractmethod
    async def add_sign_up(self, sign_up: SignUp, forget_before: datetime) -> None:
        """Keep a try, and forget the ones older than ``forget_before``."""

    @abstractmethod
    async def sign_ups(self, since: datetime) -> list[SignUp]:
        """The tries since a moment, in order."""

    @abstractmethod
    async def sign_up_refused(self, sign_up_id: UUID) -> None:
        """Note that a try created no account."""

    @abstractmethod
    async def drop_sign_up(self, sign_up_id: UUID) -> None:
        """Forget a try."""

    @abstractmethod
    async def agree_to_terms(self, account_id: UUID, terms: str) -> None:
        """Keep which terms of use an account agreed to."""

    @abstractmethod
    async def account_by_username(self, username: str) -> SyncAccount | None:
        """The account with this username (ignoring case)."""

    @abstractmethod
    async def accounts_by_email(self, email: str) -> list[SyncAccount]:
        """The accounts with this e-mail (ignoring case), oldest first."""

    @abstractmethod
    async def account_exists(self, account_id: UUID) -> bool:
        """Whether an account has this ID."""

    @abstractmethod
    async def account(self, account_id: UUID) -> SyncAccount | None:
        """The account with this ID."""

    @abstractmethod
    async def change_password(
        self, account_id: UUID, password_hash: str, keep: UUID | None, now: datetime
    ) -> None:
        """Keep the account's new password and, all together, forget its
        one-time one and log out every browser of it but ``keep``. The devices
        that sync go on."""

    @abstractmethod
    async def keep_one_time_password(self, password: OneTimePassword) -> None:
        """Keep an account's one-time password, in the place of the one it
        may have."""

    @abstractmethod
    async def one_time_password(self, account_id: UUID) -> OneTimePassword | None:
        """The account's one-time password, if one was made."""

    @abstractmethod
    async def delete_account(self, account_id: UUID) -> None:
        """Delete an account for good, all together: its log, its devices
        and itself (with the key its texts are sealed with). Its invite
        stays used, by nobody."""

    @abstractmethod
    async def add_login_attempt(
        self, attempt: LoginAttempt, forget_before: datetime
    ) -> None:
        """Keep an attempt, and forget the ones older than
        ``forget_before``."""

    @abstractmethod
    async def login_attempts(
        self, username_hash: str, address_hash: str | None, since: datetime
    ) -> list[LoginAttempt]:
        """The attempts since a moment with this username, or from this
        address, in order."""

    @abstractmethod
    async def drop_login_attempts(self, attempt_ids: Sequence[UUID]) -> None:
        """Forget these attempts."""

    @abstractmethod
    async def add_device(self, device: SyncDevice) -> None:
        """Keep a new device."""

    @abstractmethod
    async def device(self, device_id: UUID) -> SyncDevice | None:
        """The device with this ID."""

    @abstractmethod
    async def device_by_token(self, token_hash: str) -> SyncDevice | None:
        """The device whose token has this hash."""

    @abstractmethod
    async def devices(self, account_id: UUID) -> list[SyncDevice]:
        """The account's devices, in the order they joined."""

    @abstractmethod
    async def revoke_device(self, device_id: UUID, now: datetime) -> None:
        """Revoke a device's token."""

    @abstractmethod
    async def seen(
        self, device_id: UUID, now: datetime, app_version: str | None = None
    ) -> None:
        """Note that a device synced now, and the version it runs (when it
        said one)."""

    @abstractmethod
    async def append(
        self, account_id: UUID, operations: Sequence[SyncOperation], now: datetime
    ) -> int:
        """Add operations to the account's log, ignoring the ones it already
        has (by ``op_id``).

        Returns:
            int: How many were new.
        """

    @abstractmethod
    async def after(
        self, account_id: UUID, sequence: int, limit: int
    ) -> tuple[list[tuple[int, SyncOperation]], bool]:
        """The account's operations after ``sequence``, up to ``limit``.

        Returns:
            tuple: ``(sequence, operation)`` pairs in order, and whether there
            is more after them.
        """
