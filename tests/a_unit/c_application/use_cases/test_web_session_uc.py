"""A browser's way in to the web app, and the limit on wrong passwords."""

from datetime import timedelta
from uuid import uuid4

import pytest

from a_core import ValidationException
from b_domain.exceptions.sync import (
    DeviceNotAllowedError,
    SessionEndedError,
    TooManyAttemptsError,
    WrongCredentialsError,
)
from b_domain.value_objects.sync_server import WEB_SESSION, secret_hash
from c_application.dtos.sync_server_dtos import (
    ChangePasswordInputDTO,
    DeleteAccountInputDTO,
    LoggedInOutputDTO,
    LogInInputDTO,
    RegisterSyncDeviceInputDTO,
    RevokeServerDeviceInputDTO,
    ServerTokenInputDTO,
)
from c_application.use_cases.sync_server import (
    ChangePasswordUseCase,
    DeleteAccountUseCase,
    ListServerDevicesUseCase,
    LogInUseCase,
    LogOutUseCase,
    RegisterSyncDeviceUseCase,
    RevokeServerDeviceUseCase,
    WebAccountUseCase,
    WebSessionUseCase,
)
from c_application.use_cases.sync_server._password import (
    SAME_ADDRESS,
    SAME_BOTH,
    SAME_USERNAME,
    WINDOW,
)
from tests.a_unit.c_application.use_cases.test_sync_server_uc import (
    NOW,
    PASSWORD,
    FakeHasher,
    Server,
    _ops,
)

pytestmark = pytest.mark.unit


@pytest.fixture
async def server() -> Server:
    server = Server()
    await server.account(await server.invite())
    return server


async def _log_in(
    server: Server,
    username: str = "wesley",
    password: str = PASSWORD,
    address: str | None = "10.0.0.1",
    replaces: str | None = None,
    name: str = "Chrome on Android",
) -> LoggedInOutputDTO:
    return await LogInUseCase(server.store, server.clock, FakeHasher()).execute(
        LogInInputDTO(
            username=username,
            password=password,
            name=name,
            address=address,
            replaces=replaces,
        )
    )


async def _whose(server: Server, token: str) -> str:
    found = await WebSessionUseCase(server.store, server.clock).execute(
        ServerTokenInputDTO(token=token)
    )
    return found.account_id


async def _wrong(server: Server, times: int, **where: str) -> None:
    for _ in range(times):
        with pytest.raises(WrongCredentialsError):
            await _log_in(server, password="wrong password", **where)


async def test_a_browser_logs_in_and_out(server: Server) -> None:
    logged = await _log_in(server, username=" WESLEY ")

    assert logged.username == "wesley"
    assert await _whose(server, logged.token) == logged.account_id
    assert secret_hash(logged.token) in {
        d.token_hash for d in server.store.by_id.values()
    }
    assert logged.token not in repr(logged)

    out = LogOutUseCase(server.store, server.clock)
    for token in (logged.token, logged.token, "never seen"):
        await out.execute(ServerTokenInputDTO(token=token))
    with pytest.raises(DeviceNotAllowedError) as refused:
        await _whose(server, logged.token)
    assert not isinstance(refused.value, SessionEndedError)


async def test_logging_in_again_ends_the_browsers_session_before(
    server: Server,
) -> None:
    before = await _log_in(server)
    now = await _log_in(server, replaces=before.token, name=" ")

    assert await _whose(server, now.token)
    with pytest.raises(DeviceNotAllowedError):
        await _whose(server, before.token)
    assert [d.name for d in server.store.by_id.values()][-1] == "A browser"


async def test_a_session_lasts_while_it_is_used(server: Server) -> None:
    logged = await _log_in(server)
    for _ in range(3):
        server.clock.set_time(server.clock.now() + WEB_SESSION)
        assert await _whose(server, logged.token)

    server.clock.set_time(server.clock.now() + WEB_SESSION + timedelta(seconds=1))
    with pytest.raises(SessionEndedError):
        await _whose(server, logged.token)

    # The devices that sync do not end, and see it as gone
    _, mint = await server.device("mint")
    listed = await ListServerDevicesUseCase(server.store, server.clock).execute(
        ServerTokenInputDTO(token=mint)
    )
    assert [(d.name, d.web, d.revoked) for d in listed] == [
        ("Chrome on Android", True, True),
        ("mint", False, False),
    ]
    server.clock.set_time(server.clock.now() + 2 * WEB_SESSION)
    await server.pull(mint)


async def test_its_use_is_not_noted_on_every_request(server: Server) -> None:
    logged = await _log_in(server)
    (session,) = server.store.by_id

    server.clock.set_time(NOW + timedelta(minutes=59))
    await _whose(server, logged.token)
    assert server.store.by_id[session].last_seen_at is None
    server.clock.set_time(NOW + timedelta(hours=1))
    await _whose(server, logged.token)
    assert server.store.by_id[session].last_seen_at == NOW + timedelta(hours=1)


async def test_a_browser_does_not_sync_and_a_device_is_not_a_session(
    server: Server,
) -> None:
    logged = await _log_in(server)
    # A browser says no version: it does not hold the devices to one
    device, token = await server.device("mint", version="0.53.0")

    with pytest.raises(DeviceNotAllowedError):
        await server.pull(logged.token)
    with pytest.raises(DeviceNotAllowedError):
        await server.push(logged.token, _ops(device, 1))
    with pytest.raises(DeviceNotAllowedError):
        await _whose(server, token)
    await LogOutUseCase(server.store, server.clock).execute(
        ServerTokenInputDTO(token=token)
    )
    await server.pull(token, version="0.53.0")


async def test_the_account_shows_where_it_is_open(server: Server) -> None:
    await server.account(await server.invite(), username="other")
    await _log_in(server, username="other")
    mint, mint_token = await server.device("mint")
    gone = await _log_in(server, name="Firefox on Linux")
    phone = await _log_in(server)
    await LogOutUseCase(server.store, server.clock).execute(
        ServerTokenInputDTO(token=gone.token)
    )
    account = WebAccountUseCase(server.store, server.clock)

    shown = await account.execute(ServerTokenInputDTO(token=phone.token))

    assert shown.username == "wesley"
    assert [
        (d.name, d.web, d.device_id == shown.session_id) for d in shown.devices
    ] == [
        ("mint", False, False),
        ("Chrome on Android", True, True),
    ]
    # A lost device is logged out from here
    await RevokeServerDeviceUseCase(server.store, server.clock).execute(
        RevokeServerDeviceInputDTO(token=phone.token, device_id=str(mint))
    )
    with pytest.raises(DeviceNotAllowedError):
        await server.pull(mint_token)


async def test_wrong_passwords_have_a_limit(server: Server) -> None:
    await _wrong(server, SAME_BOTH - 1)
    server.clock.set_time(NOW + timedelta(minutes=5))
    await _wrong(server, 1)

    # Not even the right one, and asking again does not make it longer
    for _ in range(3):
        with pytest.raises(TooManyAttemptsError) as refused:
            await _log_in(server)
        assert refused.value.retry_at == NOW + WINDOW
    assert refused.value.seconds == 600
    assert refused.value.message == "Too many tries. You can try again in 10 minutes."
    # A device's way in counts the same
    register = RegisterSyncDeviceUseCase(server.store, server.clock, FakeHasher())
    with pytest.raises(TooManyAttemptsError):
        await register.execute(
            RegisterSyncDeviceInputDTO(
                username="wesley",
                password=PASSWORD,
                device_id=str(uuid4()),
                device_name="mint",
                address="10.0.0.1",
            )
        )
    # Somebody else's tries do not keep the owner out
    assert await _log_in(server, address="10.0.0.2")

    server.clock.set_time(NOW + WINDOW + timedelta(seconds=1))
    assert await _log_in(server)


async def test_the_right_password_forgets_the_wrong_ones(server: Server) -> None:
    for _ in range(3):
        await _wrong(server, SAME_BOTH - 1)
        assert await _log_in(server)
    assert server.store.attempts == []


async def test_an_address_and_a_username_have_limits_of_their_own(
    server: Server,
) -> None:
    for i in range(SAME_ADDRESS):
        await _wrong(server, 1, username=f"nobody-{i}")
    with pytest.raises(TooManyAttemptsError):
        await _log_in(server)

    server.clock.set_time(NOW + 2 * WINDOW)
    for i in range(SAME_USERNAME):
        await _wrong(server, 1, address=f"10.1.0.{i}")
    with pytest.raises(TooManyAttemptsError):
        await _log_in(server, address="10.2.0.1")


async def test_with_no_address_only_the_username_counts(server: Server) -> None:
    for _ in range(SAME_BOTH):
        with pytest.raises(WrongCredentialsError):
            await _log_in(server, password="wrong password", address=None)
    with pytest.raises(TooManyAttemptsError):
        await _log_in(server, address=None)
    # What was typed is not kept
    assert "wesley" not in repr(server.store.attempts)


# ------------------------------------------------------- another password


async def _change(
    server: Server, token: str, password: str = PASSWORD, new: str = "another secret"
) -> None:
    await ChangePasswordUseCase(server.store, server.clock, FakeHasher()).execute(
        ChangePasswordInputDTO(
            token=token, password=password, new_password=new, address="10.0.0.1"
        )
    )


async def test_another_password_logs_the_other_browsers_out(server: Server) -> None:
    logged = await _log_in(server)
    stranger = await _log_in(server, name="Chrome on Windows")
    device, mint = await server.device()
    await server.account(await server.invite(), "bia")
    hers = await _log_in(server, "bia")

    await _change(server, logged.token)

    assert await _whose(server, logged.token) == logged.account_id
    with pytest.raises(DeviceNotAllowedError):
        await _whose(server, stranger.token)
    await server.push(mint, _ops(device, 1))
    assert await _whose(server, hers.token) == hers.account_id
    with pytest.raises(WrongCredentialsError):
        await _log_in(server)
    assert (await _log_in(server, password="another secret")).username == "wesley"


async def test_another_password_needs_the_one_it_has(server: Server) -> None:
    logged = await _log_in(server)
    _, mint = await server.device()

    with pytest.raises(DeviceNotAllowedError):
        await _change(server, mint)
    # Not a guess: the password was not looked at
    with pytest.raises(ValidationException, match="at least 8"):
        await _change(server, logged.token, "a guess", new="short")
    with pytest.raises(ValidationException, match="already has"):
        await _change(server, logged.token, new=PASSWORD)
    for _ in range(SAME_BOTH):
        with pytest.raises(WrongCredentialsError):
            await _change(server, logged.token, "a guess")
    with pytest.raises(TooManyAttemptsError):
        await _change(server, logged.token)
    assert PASSWORD not in repr(
        ChangePasswordInputDTO(token="t", password=PASSWORD, new_password=PASSWORD)
    )


# ----------------------------------------------------- deleting the account


async def _delete(
    server: Server, token: str, password: str = PASSWORD, address: str = "10.0.0.1"
) -> None:
    await DeleteAccountUseCase(server.store, server.clock, FakeHasher()).execute(
        DeleteAccountInputDTO(token=token, password=password, address=address)
    )


async def test_deleting_the_account_leaves_nothing_of_it(server: Server) -> None:
    logged = await _log_in(server)
    device, mint = await server.device()
    await server.push(mint, _ops(device, 2))
    await server.account(await server.invite(), "bia")
    hers = await _log_in(server, "bia")
    device, phone = await server.device("phone", username="bia")
    await server.push(phone, _ops(device, 3))

    await _delete(server, logged.token)

    for token in (logged.token, mint):
        with pytest.raises(DeviceNotAllowedError):
            await _whose(server, token)
    with pytest.raises(WrongCredentialsError):
        await _log_in(server)
    # And nothing of anybody else's
    assert [a.username for a in server.store.accounts.values()] == ["bia"]
    assert await _whose(server, hers.token) == hers.account_id
    assert len(server.store.log) == 3


async def test_deleting_needs_the_password_and_a_browser(server: Server) -> None:
    logged = await _log_in(server)
    _, mint = await server.device()

    with pytest.raises(DeviceNotAllowedError):
        await _delete(server, mint)
    for _ in range(SAME_BOTH):
        with pytest.raises(WrongCredentialsError):
            await _delete(server, logged.token, "a guess")
    # Guessing is limited here as it is at the login
    with pytest.raises(TooManyAttemptsError):
        await _delete(server, logged.token)

    assert await _whose(server, logged.token) == logged.account_id
