"""Coordinator and control logic for Contract Load Manager."""

from __future__ import annotations

import inspect
import logging
from datetime import datetime, timedelta, timezone
from math import floor
from time import monotonic
from typing import Any

from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceNotFound
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_AMPS_STEP,
    CONF_CHARGER_POWER_SENSOR,
    CONF_CONTRACT_LIMIT,
    CONF_CONTROL_MODE,
    CONF_MAX_AMPS,
    CONF_MIN_AMPS,
    CONF_OVER_LIMIT_DELAY,
    CONF_PHASES,
    CONF_POLL_INTERVAL,
    CONF_POWER_SENSOR,
    CONF_RESTORE_DELAY,
    CONF_RESTORE_HYSTERESIS,
    CONF_SAFETY_MARGIN,
    CONF_TESLA_AMPS_ENTITY,
    CONF_TESLA_STOP_BELOW_MIN,
    CONF_TESLA_SWITCH_ENTITY,
    CONF_VOLTAGE,
    CONF_WRITE_COOLDOWN,
    CONF_ZENDURE_ACTUAL_POWER_ENTITY,
    CONF_ZENDURE_MIN_POWER,
    CONF_ZENDURE_POWER_ENTITY,
    DEFAULT_AMPS_STEP,
    DEFAULT_CONTRACT_LIMIT,
    DEFAULT_MAX_AMPS,
    DEFAULT_MIN_AMPS,
    DEFAULT_OVER_LIMIT_DELAY,
    DEFAULT_PHASES,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_RESTORE_DELAY,
    DEFAULT_RESTORE_HYSTERESIS,
    DEFAULT_SAFETY_MARGIN,
    DEFAULT_VOLTAGE,
    DEFAULT_WRITE_COOLDOWN,
    DEFAULT_ZENDURE_MIN_POWER,
    DOMAIN,
    MODE_PROPORTIONAL,
    MODE_STEP,
    STATE_OK,
    STATE_OVER_LIMIT,
    STATE_SHEDDING,
)

_LOGGER = logging.getLogger(__name__)


def _as_float(state: State | None) -> float | None:
    """Return the state as float, or None if unknown/unavailable/invalid."""
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


class ContractLoadCoordinator(DataUpdateCoordinator[float]):
    """Poll the grid power sensor and shed/restore controllable loads."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        """Initialize the coordinator from the config entry."""
        cfg = {**entry.data, **entry.options}
        self.entry = entry
        self.power_sensor: str = cfg[CONF_POWER_SENSOR]
        self.contract_limit = float(cfg.get(CONF_CONTRACT_LIMIT, DEFAULT_CONTRACT_LIMIT))
        self.safety_margin = float(cfg.get(CONF_SAFETY_MARGIN, DEFAULT_SAFETY_MARGIN))
        self.restore_hysteresis = float(
            cfg.get(CONF_RESTORE_HYSTERESIS, DEFAULT_RESTORE_HYSTERESIS)
        )
        self.over_limit_delay = float(
            cfg.get(CONF_OVER_LIMIT_DELAY, DEFAULT_OVER_LIMIT_DELAY)
        )
        self.restore_delay = float(cfg.get(CONF_RESTORE_DELAY, DEFAULT_RESTORE_DELAY))
        self.write_cooldown = float(cfg.get(CONF_WRITE_COOLDOWN, DEFAULT_WRITE_COOLDOWN))
        self.voltage = float(cfg.get(CONF_VOLTAGE, DEFAULT_VOLTAGE))
        self.phases = int(cfg.get(CONF_PHASES, DEFAULT_PHASES))
        self.min_amps = int(cfg.get(CONF_MIN_AMPS, DEFAULT_MIN_AMPS))
        self.max_amps = int(cfg.get(CONF_MAX_AMPS, DEFAULT_MAX_AMPS))
        self.amps_step = int(cfg.get(CONF_AMPS_STEP, DEFAULT_AMPS_STEP))
        self.control_mode: str = cfg.get(CONF_CONTROL_MODE, MODE_STEP)
        self.tesla_amps_entity: str | None = cfg.get(CONF_TESLA_AMPS_ENTITY) or None
        self.tesla_switch_entity: str | None = cfg.get(CONF_TESLA_SWITCH_ENTITY) or None
        self.tesla_stop_below_min: bool = bool(cfg.get(CONF_TESLA_STOP_BELOW_MIN, True))
        self.zendure_power_entity: str | None = cfg.get(CONF_ZENDURE_POWER_ENTITY) or None
        self.zendure_actual_power_entity: str | None = (
            cfg.get(CONF_ZENDURE_ACTUAL_POWER_ENTITY) or None
        )
        self.zendure_min_power = float(
            cfg.get(CONF_ZENDURE_MIN_POWER, DEFAULT_ZENDURE_MIN_POWER)
        )
        self.charger_power_sensor: str | None = cfg.get(CONF_CHARGER_POWER_SENSOR) or None

        coordinator_kwargs: dict[str, Any] = {}
        if "config_entry" in inspect.signature(DataUpdateCoordinator.__init__).parameters:
            coordinator_kwargs["config_entry"] = entry
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(
                seconds=float(cfg.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL))
            ),
            **coordinator_kwargs,
        )

        self.power: float | None = None
        self.unit: str | None = None
        self.status: str = STATE_OK
        self.enabled: bool = True
        self.shedding: bool = False
        self.tesla_shedding: bool = False
        self.zendure_shedding: bool = False
        self.target_amps: int | None = None
        self.last_shed_at: str | None = None
        self.last_restore_at: str | None = None

        self._over_since: float | None = None
        self._under_since: float | None = None
        self._last_amps_write: float = 0.0
        self._last_zendure_write: float = 0.0
        self._saved_tesla_amps: float | None = None
        self._saved_zendure_power: float | None = None
        self._tesla_stopped_by_us: bool = False
        self._zendure_reduced_by_us: bool = False

    @property
    def effective_limit(self) -> float:
        """Limit actually targeted, minus the safety margin."""
        return self.contract_limit * (1 - self.safety_margin / 100)

    @property
    def restore_threshold(self) -> float:
        """Power below which loads are restored (margin + hysteresis)."""
        return self.contract_limit * (
            1 - (self.safety_margin + self.restore_hysteresis) / 100
        )

    @property
    def available_power(self) -> float | None:
        """Headroom left before the effective limit."""
        if self.power is None:
            return None
        return self.effective_limit - self.power

    @property
    def zendure_actual_power(self) -> float | None:
        """Current Zendure battery charging power (W), if a sensor is configured."""
        if not self.zendure_actual_power_entity:
            return None
        return _as_float(self.hass.states.get(self.zendure_actual_power_entity))

    @property
    def diagnostic_attributes(self) -> dict[str, Any]:
        """Shedding details exposed as attributes of the status sensor."""
        tesla_current = _as_float(
            self.hass.states.get(self.tesla_amps_entity) if self.tesla_amps_entity else None
        )
        zendure_current = _as_float(
            self.hass.states.get(self.zendure_power_entity)
            if self.zendure_power_entity
            else None
        )
        charger_draw = self._charger_draw()
        return {
            "power": self.power,
            "unit": self.unit,
            "contract_limit": self.contract_limit,
            "effective_limit": self.effective_limit,
            "restore_threshold": self.restore_threshold,
            "control_mode": self.control_mode,
            "charger_power_sensor": self.charger_power_sensor,
            "charger_draw": charger_draw,
            "house_power": (self.power - charger_draw) if self.power is not None else None,
            "ev_headroom": (self.effective_limit - self.power + charger_draw)
            if self.power is not None
            else None,
            "tesla_amps_entity": self.tesla_amps_entity,
            "tesla_current_amps": tesla_current,
            "tesla_target_amps": self.target_amps,
            "tesla_shedding": self.tesla_shedding,
            "tesla_amps_before_shed": self._saved_tesla_amps,
            "tesla_charging_stopped": self._tesla_stopped_by_us,
            "zendure_power_entity": self.zendure_power_entity,
            "zendure_current_limit": zendure_current,
            "zendure_actual_power": self.zendure_actual_power,
            "zendure_actual_power_entity": self.zendure_actual_power_entity,
            "zendure_shedding": self.zendure_shedding,
            "zendure_limit_before_shed": self._saved_zendure_power,
            "last_shed_at": self.last_shed_at,
            "last_restore_at": self.last_restore_at,
        }

    async def _async_update_data(self) -> float:
        """Fetch the power sensor and run the control logic."""
        state = self.hass.states.get(self.power_sensor)
        power = _as_float(state)
        if power is None:
            raise UpdateFailed(f"Power sensor {self.power_sensor} is unavailable")
        self.power = power
        self.unit = (
            state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) if state is not None else None
        )
        await self._async_evaluate(power)
        return power

    async def _async_evaluate(self, power: float) -> None:
        """Decide whether to shed or restore loads."""
        if not self.enabled:
            return
        now = monotonic()
        eff = self.effective_limit
        if power >= eff:
            self._under_since = None
            if self._over_since is None:
                self._over_since = now
            if not self.shedding:
                self.status = STATE_OVER_LIMIT
            if now - self._over_since >= self.over_limit_delay:
                await self._async_shed(power, now)
        else:
            self._over_since = None
            if self.shedding:
                if power <= self.restore_threshold:
                    if self._under_since is None:
                        self._under_since = now
                    if now - self._under_since >= self.restore_delay:
                        await self._async_restore(power, now)
                else:
                    self._under_since = None
            else:
                self.status = STATE_OK
                current_amps = _as_float(
                    self.hass.states.get(self.tesla_amps_entity)
                    if self.tesla_amps_entity
                    else None
                )
                if self.control_mode == MODE_PROPORTIONAL:
                    await self._async_modulate(power, now)
                elif current_amps is not None:
                    # Step mode: keep raising the charge toward the maximum
                    # affordable amps whenever there is headroom.
                    await self._async_raise(power, now, current_amps)
                if current_amps is not None and self.target_amps is None:
                    self.target_amps = int(current_amps)

    def _charger_draw(self) -> float:
        """Current EV charger draw in W.

        Takes the larger of:
        - the charger power sensor, when it reports a positive value;
        - the current amps x voltage x phases while the car is charging.

        The car is considered charging when the charging switch is on; if the
        switch state is unknown/unavailable (or no switch is configured), any
        positive configured amps count as charging. Overestimating the draw is
        the safe direction: it only lowers the target amps, never exceeds the
        limit.
        """
        per_phase = self.voltage * self.phases
        draw = 0.0
        if self.charger_power_sensor:
            value = _as_float(self.hass.states.get(self.charger_power_sensor))
            if value is not None:
                draw = max(value, 0.0)
        if per_phase > 0 and self.tesla_amps_entity:
            current = _as_float(self.hass.states.get(self.tesla_amps_entity))
            if current is not None and current > 0:
                charging = True
                if self.tesla_switch_entity:
                    switch = self.hass.states.get(self.tesla_switch_entity)
                    if switch is None or switch.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                        charging = True
                    else:
                        charging = switch.state == "on"
                if charging:
                    draw = max(draw, current * per_phase)
        return draw

    def _house_power(self, power: float) -> float:
        """Total power minus the EV charger draw."""
        return power - self._charger_draw()

    def _proportional_target(self, power: float) -> int:
        """Amps that fit in the remaining headroom (voltage x phases)."""
        per_phase = self.voltage * self.phases
        if per_phase <= 0:
            return self.max_amps
        available = self.effective_limit - self._house_power(power)
        target = int(floor(available / per_phase))
        return max(0, min(self.max_amps, target))

    def _max_affordable_amps(self, power: float) -> int:
        """Highest charging amps that still fit under the effective limit.

        The charger draw is credited so the current charge counts toward the
        limit: headroom = effective_limit - (total power - charger draw).
        """
        per_phase = self.voltage * self.phases
        if per_phase <= 0:
            return self.max_amps
        charger = self._charger_draw()
        headroom = self.effective_limit - (power - charger)
        affordable = int(floor(headroom / per_phase))
        return max(self.min_amps, min(self.max_amps, affordable))

    async def _async_modulate(self, power: float, now: float) -> None:
        """Proportional mode: continuously match amps to available power."""
        target = self._proportional_target(power)
        self.target_amps = target
        if target < self.min_amps:
            await self._async_shed(power, now)
            return
        await self._async_write_tesla_amps(float(target), now)

    async def _async_raise(self, power: float, now: float, current_amps: float) -> None:
        """Step mode: raise the EV amps toward the maximum affordable amps.

        Runs on every poll while under the limit, so the charge climbs back to
        max_amps as soon as there is enough headroom, not only right after a restore.
        """
        affordable = self._max_affordable_amps(power)
        self.target_amps = max(int(current_amps), affordable)
        if affordable <= int(current_amps):
            return
        new_amps = min(affordable, int(current_amps) + self.amps_step)
        await self._async_write_tesla_amps(float(new_amps), now, current_amps)

    async def _async_shed(self, power: float, now: float) -> None:
        """Reduce controllable loads because the limit is reached."""
        if not self.shedding:
            self.last_shed_at = datetime.now(timezone.utc).isoformat()
        self.shedding = True
        self.status = STATE_SHEDDING

        if self.zendure_power_entity:
            current = _as_float(self.hass.states.get(self.zendure_power_entity))
            if current is not None:
                self.zendure_shedding = True
                if not self._zendure_reduced_by_us:
                    self._saved_zendure_power = current
                    self._zendure_reduced_by_us = True
                if (
                    current > self.zendure_min_power
                    and now - self._last_zendure_write >= self.write_cooldown
                ):
                    await self._async_set_number(
                        self.zendure_power_entity, self.zendure_min_power
                    )
                    self._last_zendure_write = now

        if self.tesla_amps_entity:
            current = _as_float(self.hass.states.get(self.tesla_amps_entity))
            if current is not None:
                self.tesla_shedding = True
                if self._saved_tesla_amps is None:
                    self._saved_tesla_amps = current
                if self.control_mode == MODE_PROPORTIONAL:
                    target = self._proportional_target(power)
                else:
                    target = int(max(self.min_amps, current - self.amps_step))
                if target < self.min_amps:
                    if self.tesla_stop_below_min and self.tesla_switch_entity:
                        await self._async_turn(self.tesla_switch_entity, False)
                        self._tesla_stopped_by_us = True
                    target = self.min_amps
                self.target_amps = target
                await self._async_write_tesla_amps(float(target), now, current)

    async def _async_restore(self, power: float, now: float) -> None:
        """Restore the loads, raising the EV charge to the maximum affordable."""
        _LOGGER.info("Restoring loads below restore threshold")
        self.shedding = False
        self.tesla_shedding = False
        self.zendure_shedding = False
        self.status = STATE_OK
        self.last_restore_at = datetime.now(timezone.utc).isoformat()
        self._over_since = None
        self._under_since = None

        if (
            self._zendure_reduced_by_us
            and self._saved_zendure_power is not None
            and self.zendure_power_entity
        ):
            await self._async_set_number(
                self.zendure_power_entity, self._saved_zendure_power
            )
            self._last_zendure_write = now
        self._zendure_reduced_by_us = False
        self._saved_zendure_power = None

        if self._tesla_stopped_by_us and self.tesla_switch_entity:
            await self._async_turn(self.tesla_switch_entity, True)
            self._tesla_stopped_by_us = False

        if self.tesla_amps_entity:
            target = self._max_affordable_amps(power)
            if now - self._last_amps_write >= self.write_cooldown:
                await self._async_set_number(self.tesla_amps_entity, float(target))
                self._last_amps_write = now
            self.target_amps = target
        else:
            current = _as_float(
                self.hass.states.get(self.tesla_amps_entity)
                if self.tesla_amps_entity
                else None
            )
            self.target_amps = int(current) if current is not None else None
        self._saved_tesla_amps = None

    async def _async_write_tesla_amps(
        self, value: float, now: float, current: float | None = None
    ) -> None:
        """Write the charging amps, rate-limited and only on change."""
        if not self.tesla_amps_entity:
            return
        if current is None:
            current = _as_float(self.hass.states.get(self.tesla_amps_entity))
        if current is not None and abs(value - current) < 1:
            return
        if now - self._last_amps_write < self.write_cooldown:
            return
        await self._async_set_number(self.tesla_amps_entity, value)
        self._last_amps_write = now

    async def _async_set_number(self, entity_id: str, value: float) -> None:
        """Call number.set_value, logging failures instead of crashing."""
        try:
            await self.hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": entity_id, "value": value},
                blocking=True,
            )
        except (ServiceNotFound, HomeAssistantError) as err:
            _LOGGER.warning("Failed to set %s to %s: %s", entity_id, value, err)

    async def _async_turn(self, entity_id: str, turn_on: bool) -> None:
        """Turn a switch on/off, logging failures instead of crashing."""
        try:
            await self.hass.services.async_call(
                "homeassistant",
                "turn_on" if turn_on else "turn_off",
                {"entity_id": entity_id},
                blocking=True,
            )
        except (ServiceNotFound, HomeAssistantError) as err:
            _LOGGER.warning(
                "Failed to turn %s %s: %s", "on" if turn_on else "off", entity_id, err
            )