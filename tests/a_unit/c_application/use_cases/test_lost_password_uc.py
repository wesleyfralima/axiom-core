"""A one-time password, for who lost theirs."""

import re

import pytest

from a_core import ValidationException
from b_domain.exceptions.sync import (
    DeviceNotAllowedError,
    NewPasswordNeededError,
    TooManyAttemptsError,
    WrongCredentialsError,
)
from b_domain.value_objects.sync_server import as_typed, new_password
from c_application.dtos.sync_server_dtos import (
    ChangePasswordInputDTO,
    LoggedInOutputDTO,
    LogInInputDTO,
    MakePasswordInputDTO,
    PasswordMadeOutputDTO,
    RegisterSyncDeviceInputDTO,
    ServerTokenInputDTO,
)
from c_application.use_cases.sync_server import (
    ChangePasswordUseCase,
    FindAccountsUseCase,
    LogInUseCase,
    MakePasswordUseCase,
    RegisterSyncDeviceUseCase,
    WebSessionUseCase,
)
from c_application.use_cases.sync_server._password import SAME_BOTH
from c_application.use_cases.sync_server.lost_password import GOOD_FOR
from tests.a_unit.c_application.use_cases.test_sign_up_uc import _sign_up
from tests.a_unit.c_application.use_cases.test_sync_server_uc import (
    NOW,
    PASSWORD,
    FakeHasher,
    Server,
    _ops,
)

pytestmark = pytest.mark.unit

NEW = "a new secret"


@pytest.fixture
async def server() -> Server:
    """Wesley runs it; Ana has an account."""
    server = Server()
    await server.account(await server.invite())
    await _sign_up(server, email="Ana@Example.com")
    return server


async def _log_in(
    server: Server,
    username: str = "ana",
    password: str = PASSWORD,
    new: str | None = None,
) -> LoggedInOutputDTO:
    return await LogInUseCase(server.store, server.clock, FakeHasher()).execute(
        LogInInputDTO(
            username=username,
            password=password,
            new_password=new,
            name="Chrome on Android",
            address="10.0.0.9",
        )
    )


async def _is_in(server: Server, token: str) -> bool:
    try:
        await WebSessionUseCase(server.store, server.clock).execute(
            ServerTokenInputDTO(token=token)
        )
    except DeviceNotAllowedError:
        return False
    return True


async def _make(
    server: Server,
    username: str = "ana",
    email: str = "ana@example.com",
    password: str = PASSWORD,
    token: str | None = None,
) -> PasswordMadeOutputDTO:
    asking: str = token or (await _log_in(server, "wesley")).token
    return await MakePasswordUseCase(server.store, server.clock, FakeHasher()).execute(
        MakePasswordInputDTO(
            token=asking,
            password=password,
            username=username,
            email=email,
            address="10.0.0.1",
        )
    )


def test_it_is_easy_to_read_and_to_type() -> None:
    made = {new_password() for _ in range(50)}
    assert len(made) == 50
    assert all(
        re.fullmatch(r"[a-hjkmnp-z2-9]{4}(-[a-hjkmnp-z2-9]{4}){2}", m) for m in made
    )
    assert as_typed("  KFMW 7tqr\u2013x9hd ") == "kfmw7tqrx9hd"


async def test_the_accounts_of_an_email(server: Server) -> None:
    find = FindAccountsUseCase(server.store, server.clock)
    await _sign_up(server, username="ana.work", email="ana@example.com")

    found = await find.execute(" ANA@example.com ")
    assert [(a.username, a.email) for a in found] == [
        ("ana", "Ana@Example.com"),
        ("ana.work", "ana@example.com"),
    ]
    assert found[0].created_at == NOW.isoformat()
    assert await find.execute("nobody@example.com") == []
    with pytest.raises(ValidationException, match="not an e-mail"):
        await find.execute("ana")


async def test_it_opens_the_account_once_for_another_one(server: Server) -> None:
    before = await _log_in(server)
    device, mint = await server.device(username="ana")
    made = await _make(server)
    assert (made.username, made.email) == ("ana", "Ana@Example.com")
    assert made.until == (NOW + GOOD_FOR).isoformat()
    assert made.password not in repr(made)
    assert (
        as_typed(made.password)
        in server.store.once[
            (await server.store.account_by_username("ana")).account_id  # type: ignore[union-attr]
        ].password_hash
    )

    # What it needs is said, and nothing changed yet
    with pytest.raises(NewPasswordNeededError, match="Choose a new password"):
        await _log_in(server, password=made.password)
    assert await _is_in(server, before.token)
    with pytest.raises(ValidationException, match="at least 8"):
        await _log_in(server, password=made.password, new="short")
    with pytest.raises(ValidationException, match="not the one you got"):
        await _log_in(server, password=made.password, new=made.password.upper())

    logged = await _log_in(server, password=f" {made.password.upper()} ", new=NEW)

    assert await _is_in(server, logged.token)
    # The other browsers are out; what syncs goes on
    assert not await _is_in(server, before.token)
    await server.push(mint, _ops(device, 1))
    assert (await _log_in(server, password=NEW)).username == "ana"
    for old in (made.password, PASSWORD):
        with pytest.raises(WrongCredentialsError):
            await _log_in(server, password=old, new="yet another one")


async def test_the_one_it_has_goes_on_until_then(server: Server) -> None:
    made = await _make(server)
    # A new one with it is not looked at
    assert await _log_in(server, new=NEW)
    with pytest.raises(NewPasswordNeededError):
        await _log_in(server, password=made.password)

    # Changed in the app: the one-time one is over
    logged = await _log_in(server)
    await ChangePasswordUseCase(server.store, server.clock, FakeHasher()).execute(
        ChangePasswordInputDTO(token=logged.token, password=PASSWORD, new_password=NEW)
    )
    with pytest.raises(WrongCredentialsError):
        await _log_in(server, password=made.password)


async def test_it_ends_and_another_takes_its_place(server: Server) -> None:
    first = await _make(server)
    second = await _make(server)
    with pytest.raises(WrongCredentialsError):
        await _log_in(server, password=first.password)
    with pytest.raises(NewPasswordNeededError):
        await _log_in(server, password=second.password)

    server.clock.set_time(NOW + GOOD_FOR)
    with pytest.raises(WrongCredentialsError):
        await _log_in(server, password=second.password)


async def test_it_only_opens_its_own_account_and_not_a_device(server: Server) -> None:
    made = await _make(server)
    with pytest.raises(WrongCredentialsError):
        await _log_in(server, "wesley", made.password)
    # A device has nowhere to choose the next one
    with pytest.raises(WrongCredentialsError):
        await RegisterSyncDeviceUseCase(
            server.store, server.clock, FakeHasher()
        ).execute(
            RegisterSyncDeviceInputDTO(
                username="ana",
                password=made.password,
                device_id="8c6f6c57-5d7c-4a7c-9a57-0f5b0d6f3f11",
                device_name="mint",
            )
        )


async def test_only_to_the_accounts_own_address(server: Server) -> None:
    with pytest.raises(ValidationException, match="has that e-mail"):
        await _make(server, email="somebody@example.com")
    with pytest.raises(ValidationException, match="has that e-mail"):
        await _make(server, username="wesley")
    assert server.store.once == {}


async def test_who_makes_it_types_their_own_password(server: Server) -> None:
    token = (await _log_in(server, "wesley")).token
    for _ in range(SAME_BOTH):
        with pytest.raises(WrongCredentialsError):
            await _make(server, password="a guess", token=token)
    with pytest.raises(TooManyAttemptsError):
        await _make(server, token=token)
    with pytest.raises(DeviceNotAllowedError):
        await _make(server, token="nobody's")
    assert server.store.once == {}
