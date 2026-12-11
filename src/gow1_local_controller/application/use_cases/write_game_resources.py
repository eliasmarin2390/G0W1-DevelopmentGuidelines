"""CRC-gated one-shot writes with independent read-back verification."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Protocol

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.resource_write import (
    ResourceWriteAction,
    ResourceWriteResult,
)
from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
    GameMemoryReadError,
    GameResourceReader,
)
from gow1_local_controller.application.ports.game_resource_writer import (
    GameResourceWriter,
)
from gow1_local_controller.application.use_cases.read_game_resources import (
    HEALTH_CURRENT_ADDRESS,
    HEALTH_MAX_ADDRESS,
    MAGIC_ADDRESS,
    RAGE_ADDRESS,
    RED_ORBS_ADDRESS,
    SUPPORTED_GAME_CRC,
)

_MAX_INT32 = 0x7FFFFFFF
_MAX_FLOAT_RESOURCE = 1_000_000.0
_MAGIC_RESTORE_VALUE = 100.0
_RAGE_RESTORE_VALUE = 100.0


class _StatusQuery(Protocol):
    def execute(self) -> EmulatorSnapshot: ...


class _ProcessProbe(Protocol):
    def is_running(self) -> bool: ...


class WriteGameResources:
    """Perform explicit, CRC-gated one-shot resource operations."""

    def __init__(
        self,
        status_query: _StatusQuery,
        process_probe: _ProcessProbe,
        reader_factory: Callable[[], GameResourceReader],
        writer_factory: Callable[[], GameResourceWriter],
    ) -> None:
        self._status_query = status_query
        self._process_probe = process_probe
        self._reader_factory = reader_factory
        self._writer_factory = writer_factory

    def execute(
        self,
        action: ResourceWriteAction,
        amount: int | None = None,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> ResourceWriteResult:
        """Validate game identity and bounds before writing and reading back."""
        if action is ResourceWriteAction.ADD_RED_ORBS:
            error = self._validate_orb_amount(amount)
            if error is not None:
                return self._failure(action, error)
        elif amount is not None:
            return self._failure(action, "Esta operación no acepta una cantidad.")

        error = self._validate_game(is_cancelled)
        if error is not None:
            return self._failure(action, error)

        write_attempted = False
        write_error: str | None = None
        try:
            if action is ResourceWriteAction.RESTORE_HEALTH:
                requested = self._read_maximum_health(is_cancelled)
                address = HEALTH_CURRENT_ADDRESS
                write_float = True
            elif action is ResourceWriteAction.RESTORE_MAGIC:
                self._read_current_float(MAGIC_ADDRESS, "magia", is_cancelled)
                requested = _MAGIC_RESTORE_VALUE
                address = MAGIC_ADDRESS
                write_float = True
            elif action is ResourceWriteAction.RESTORE_RAGE:
                self._read_current_float(RAGE_ADDRESS, "furia", is_cancelled)
                requested = _RAGE_RESTORE_VALUE
                address = RAGE_ADDRESS
                write_float = True
            elif action is ResourceWriteAction.ADD_RED_ORBS:
                if amount is None:
                    return self._failure(action, "Falta indicar la cantidad de orbes.")
                current = self._read_orbs(is_cancelled)
                if current + amount > _MAX_INT32:
                    return self._failure(
                        action, "La cantidad excede el límite de orbes Int32."
                    )
                requested = current + amount
                address = RED_ORBS_ADDRESS
                write_float = False
            else:
                return self._failure(
                    action, "La operación solicitada no está habilitada."
                )

            error = self._validate_game(is_cancelled)
            if error is not None:
                return self._failure(action, error)
            self._validate_address(address)
            with self._writer_factory() as writer:
                error = self._validate_game(is_cancelled)
                if error is not None:
                    return self._failure(action, error)
                write_attempted = True
                try:
                    if write_float:
                        writer.write_float32(address, float(requested))
                    else:
                        writer.write_int32(address, int(requested))
                except Exception as exc:
                    write_error = str(exc)
        except Exception as exc:
            if not write_attempted:
                return self._failure(action, f"La operación falló: {exc}")
            if write_error is None:
                write_error = str(exc)

        try:
            verified = self._read_written_value(action, None)
        except Exception as exc:
            detail = (
                f"; error informado por la escritura: {write_error}"
                if write_error
                else ""
            )
            return self._failure(
                action, f"No se pudo verificar la escritura: {exc}{detail}"
            )

        if write_error is not None:
            return self._failure(
                action,
                f"La escritura informó un error; lectura posterior: {verified}. "
                f"{write_error}",
                verified,
            )

        if is_cancelled is not None and is_cancelled():
            return self._failure(
                action,
                f"La operación se canceló al cerrar; lectura posterior: {verified}.",
                verified,
            )

        error = self._validate_game(is_cancelled)
        if error is not None:
            return self._failure(action, error, verified)

        matches = (
            math.isclose(float(verified), float(requested), rel_tol=0, abs_tol=1e-5)
            if write_float
            else verified == requested
        )
        if not matches:
            return self._failure(
                action,
                f"La verificación devolvió {verified}; se solicitó {requested}.",
                verified,
            )
        if action is ResourceWriteAction.RESTORE_HEALTH:
            message = f"Vida restaurada y verificada: {verified:g}."
        elif action is ResourceWriteAction.RESTORE_MAGIC:
            message = f"Magia restaurada y verificada: {verified:g}."
        elif action is ResourceWriteAction.RESTORE_RAGE:
            message = f"Furia de los dioses restaurada y verificada: {verified:g}."
        else:
            message = f"Orbes actualizados y verificados: {verified}."
        return ResourceWriteResult(action, True, message, verified)

    def _validate_game(self, is_cancelled: Callable[[], bool] | None) -> str | None:
        if is_cancelled is not None and is_cancelled():
            return "Operación cancelada al cerrar la aplicación."
        try:
            if not self._process_probe.is_running():
                return "No se encontró el proceso de PCSX2."
            snapshot = self._status_query.execute()
        except Exception as exc:
            return f"No se pudo validar PCSX2 mediante PINE: {exc}"
        if is_cancelled is not None and is_cancelled():
            return "Operación cancelada al cerrar la aplicación."
        if snapshot.state is EmulatorRunState.SHUTDOWN:
            return "No hay un juego activo en PCSX2."
        if not snapshot.game_title or not snapshot.game_crc:
            return "PINE no confirmó un juego activo."
        if snapshot.game_crc.strip().upper() != SUPPORTED_GAME_CRC:
            return f"CRC no admitido: {snapshot.game_crc}. No se escribió memoria."
        return None

    def _read_maximum_health(self, is_cancelled: Callable[[], bool] | None) -> float:
        if is_cancelled is not None and is_cancelled():
            raise GameMemoryReadError("Operación cancelada.")
        self._validate_address(HEALTH_MAX_ADDRESS)
        with self._reader_factory() as reader:
            value = reader.read_float32(HEALTH_MAX_ADDRESS)
        if not math.isfinite(value) or not 0 < value <= _MAX_FLOAT_RESOURCE:
            raise ValueError("La vida máxima leída no es válida.")
        return value

    def _read_current_float(
        self,
        address: int,
        resource_name: str,
        is_cancelled: Callable[[], bool] | None,
    ) -> float:
        """Read the current resource before restoring its explicitly requested value."""
        if is_cancelled is not None and is_cancelled():
            raise GameMemoryReadError("Operación cancelada.")
        self._validate_address(address)
        with self._reader_factory() as reader:
            value = reader.read_float32(address)
        if not math.isfinite(value) or not 0 <= value <= _MAX_FLOAT_RESOURCE:
            raise ValueError(f"El valor actual de {resource_name} no es válido.")
        return value

    def _read_orbs(self, is_cancelled: Callable[[], bool] | None) -> int:
        if is_cancelled is not None and is_cancelled():
            raise GameMemoryReadError("Operación cancelada.")
        self._validate_address(RED_ORBS_ADDRESS)
        with self._reader_factory() as reader:
            value = reader.read_int32(RED_ORBS_ADDRESS)
        if not 0 <= value <= _MAX_INT32:
            raise ValueError("El contador actual de orbes no es válido.")
        return value

    def _read_written_value(
        self,
        action: ResourceWriteAction,
        is_cancelled: Callable[[], bool] | None,
    ) -> float | int:
        if is_cancelled is not None and is_cancelled():
            raise GameMemoryReadError("Verificación cancelada.")
        with self._reader_factory() as reader:
            if action is ResourceWriteAction.RESTORE_HEALTH:
                return reader.read_float32(HEALTH_CURRENT_ADDRESS)
            if action is ResourceWriteAction.RESTORE_MAGIC:
                return reader.read_float32(MAGIC_ADDRESS)
            if action is ResourceWriteAction.RESTORE_RAGE:
                return reader.read_float32(RAGE_ADDRESS)
            return reader.read_int32(RED_ORBS_ADDRESS)

    @staticmethod
    def _validate_orb_amount(amount: int | None) -> str | None:
        if amount is None or isinstance(amount, bool) or not isinstance(amount, int):
            return "Introduce una cantidad entera de orbes."
        if not 0 < amount <= _MAX_INT32:
            return "La cantidad debe estar entre 1 y 2 147 483 647."
        return None

    @staticmethod
    def _validate_address(address: int) -> None:
        if isinstance(address, bool) or not isinstance(address, int):
            raise TypeError("La dirección debe ser un entero.")
        if address < 0 or address + 4 > EE_MAIN_RAM_SIZE:
            raise ValueError("La dirección excede los límites de EE RAM.")

    @staticmethod
    def _failure(
        action: ResourceWriteAction,
        message: str,
        verified_value: float | int | None = None,
    ) -> ResourceWriteResult:
        return ResourceWriteResult(action, False, message, verified_value)
