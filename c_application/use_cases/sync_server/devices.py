from dataclasses import replace
from datetime import datetime
from uuid import UUID

from a_core import EntityNotFound
from b_domain.value_objects.sync_server import SyncDevice
from c_application.dtos.sync_server_dtos import (
    RevokeServerDeviceInputDTO,
    ServerDeviceOutputDTO,
    ServerTokenInputDTO,
)
from c_application.use_cases.sync_server._common import (
    SyncServerUseCase,
    device_output,
    parse_uuid,
)


class ListServerDevicesUseCase(
    SyncServerUseCase[ServerTokenInputDTO, list[ServerDeviceOutputDTO]]
):
    """The account's devices."""

    async def execute(
        self, request: ServerTokenInputDTO
    ) -> list[ServerDeviceOutputDTO]:
        """List them.

        Raises:
            DeviceNotAllowedError: If the token is unknown or revoked.
        """
        caller: SyncDevice = await self._caller(request.token)
        now: datetime = self.clock.now()
        return [
            device_output(d, now) for d in await self.store.devices(caller.account_id)
        ]


class RevokeServerDeviceUseCase(
    SyncServerUseCase[RevokeServerDeviceInputDTO, ServerDeviceOutputDTO]
):
    """Revoke one of the account's devices (a lost phone), or log a browser
    out."""

    async def execute(
        self, request: RevokeServerDeviceInputDTO
    ) -> ServerDeviceOutputDTO:
        """Revoke it.

        Raises:
            DeviceNotAllowedError: If the token is unknown or revoked.
            ValidationException: If the ID is not valid.
            EntityNotFound: If the account has no such device.
        """
        me: SyncDevice = await self._caller(request.token)
        device_id: UUID = parse_uuid(request.device_id, "device ID")
        target: SyncDevice | None = await self.store.device(device_id)
        if target is None or target.account_id != me.account_id:
            raise EntityNotFound(entity_name="Device", identifier=request.device_id)
        now: datetime = self.clock.now()
        if target.revoked_at is None:
            await self.store.revoke_device(device_id, now)
        return device_output(replace(target, revoked_at=target.revoked_at or now), now)
