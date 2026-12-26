"""Checking an account's password, with a limit on how many are tried.

Wrong ones are counted for ``WINDOW``, in three ways: the same username from
the same address (somebody guessing), an address whatever the username
(somebody trying a password on many accounts), and a username whatever the
address (somebody guessing from many places). The last one is high, as it
also keeps the owner out while it lasts: who is logged in stays so.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from b_domain.exceptions.sync import TooManyAttemptsError, WrongCredentialsError
from b_domain.ports.password_hasher import PasswordHasher
from b_domain.ports.providers import ClockProvider
from b_domain.ports.sync_server_store import SyncServerStore
from b_domain.value_objects.sync_server import (
    LoginAttempt,
    OneTimePassword,
    SyncAccount,
    as_typed,
    secret_hash,
)
from c_application.use_cases.sync_server._common import SyncServerUseCase

WINDOW: timedelta = timedelta(minutes=15)
"""How long a wrong password counts."""

SAME_BOTH: int = 5
SAME_ADDRESS: int = 20
SAME_USERNAME: int = 30


class PasswordUseCase[TRequest, TResponse](SyncServerUseCase[TRequest, TResponse]):
    """A use case that starts with a username and a password."""

    def __init__(
        self, store: SyncServerStore, clock: ClockProvider, hasher: PasswordHasher
    ):
        super().__init__(store, clock)
        self.hasher = hasher

    async def _check_password(
        self, username: str, password: str, address: str | None
    ) -> SyncAccount:
        """The account, if the password is its own.

        Raises:
            WrongCredentialsError: If the username or password is wrong.
            TooManyAttemptsError: After too many wrong ones: the password is
                not even looked at.
        """
        account, _ = await self._checked(username, password, address, one_time=False)
        return account

    async def _checked(
        self, username: str, password: str, address: str | None, *, one_time: bool
    ) -> tuple[SyncAccount, bool]:
        """The account, if the password is its own or, with ``one_time``, the
        one made for who lost it; and whether it is that one.

        Raises:
            WrongCredentialsError: If the username or password is wrong.
            TooManyAttemptsError: After too many wrong ones.
        """
        username = username.strip()
        mine = LoginAttempt(
            attempt_id=uuid4(),
            username_hash=secret_hash(username.lower()),
            address_hash=secret_hash(address) if address else None,
            at=self.clock.now(),
        )
        since: datetime = mine.at - WINDOW
        # Kept before it is checked: many at once count each other
        await self.store.add_login_attempt(mine, since)
        others: list[LoginAttempt] = [
            a
            for a in await self.store.login_attempts(
                mine.username_hash, mine.address_hash, since
            )
            if a.attempt_id != mine.attempt_id
        ]
        retry_at: datetime | None = _blocked_until(mine, others)
        if retry_at is not None:
            await self.store.drop_login_attempts([mine.attempt_id])
            raise TooManyAttemptsError(retry_at, mine.at)

        account: SyncAccount | None = await self.store.account_by_username(username)
        if account is None:
            # As slow as a wrong password: the time does not tell which
            # usernames exist
            self.hasher.hash(password)
            raise WrongCredentialsError("Wrong username or password.")
        own: bool = self.hasher.verify(password, account.password_hash)
        if not own and not (one_time and await self._opens_once(account, password)):
            raise WrongCredentialsError("Wrong username or password.")
        await self.store.drop_login_attempts(
            [mine.attempt_id, *(a.attempt_id for a in others if _same_both(a, mine))]
        )
        return account, not own

    async def _opens_once(self, account: SyncAccount, password: str) -> bool:
        """Whether it is the account's one-time password, still good."""
        made: OneTimePassword | None = await self.store.one_time_password(
            account.account_id
        )
        return (
            made is not None
            and self.clock.now() < made.until
            and self.hasher.verify(as_typed(password), made.password_hash)
        )


def _same_both(one: LoginAttempt, other: LoginAttempt) -> bool:
    return (one.username_hash, one.address_hash) == (
        other.username_hash,
        other.address_hash,
    )


def _blocked_until(mine: LoginAttempt, others: list[LoginAttempt]) -> datetime | None:
    """When an attempt may be made, if the ones before it (in order) are too
    many now."""
    counted: list[tuple[int, list[LoginAttempt]]] = [
        (SAME_BOTH, [a for a in others if _same_both(a, mine)]),
        (SAME_USERNAME, [a for a in others if a.username_hash == mine.username_hash]),
    ]
    if mine.address_hash is not None:
        counted.append(
            (SAME_ADDRESS, [a for a in others if a.address_hash == mine.address_hash])
        )
    return max(
        (tried[-most].at + WINDOW for most, tried in counted if len(tried) >= most),
        default=None,
    )
