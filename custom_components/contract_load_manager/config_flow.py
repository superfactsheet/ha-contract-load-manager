"""Config flow for Contract Load Manager."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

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
)

OPTIONAL_TEXT_ENTITY_KEYS = (
    CONF_TESLA_AMPS_ENTITY,
    CONF_TESLA_SWITCH_ENTITY,
    CONF_ZENDURE_POWER_ENTITY,
    CONF_ZENDURE_ACTUAL_POWER_ENTITY,
)


def _build_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """Build the form schema, pre-filled with the given defaults."""
    defaults = defaults or {}

    def d(key: str, fallback: Any) -> Any:
        value = defaults.get(key, fallback)
        return fallback if value is None else value

    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=d(CONF_NAME, "Contract Load Manager")): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT)
            ),
            vol.Required(
                CONF_POWER_SENSOR, default=d(CONF_POWER_SENSOR, "")
            ): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor",
                    device_class=[
                        SensorDeviceClass.POWER,
                        SensorDeviceClass.APPARENT_POWER,
                    ],
                )
            ),
            vol.Required(
                CONF_CONTRACT_LIMIT, default=d(CONF_CONTRACT_LIMIT, DEFAULT_CONTRACT_LIMIT)
            ): NumberSelector(
                NumberSelectorConfig(min=0, max=100000, step=1, mode=NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_SAFETY_MARGIN, default=d(CONF_SAFETY_MARGIN, DEFAULT_SAFETY_MARGIN)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=50,
                    step=0.5,
                    mode=NumberSelectorMode.SLIDER,
                    unit_of_measurement="%",
                )
            ),
            vol.Required(
                CONF_RESTORE_HYSTERESIS,
                default=d(CONF_RESTORE_HYSTERESIS, DEFAULT_RESTORE_HYSTERESIS),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=50,
                    step=0.5,
                    mode=NumberSelectorMode.SLIDER,
                    unit_of_measurement="%",
                )
            ),
            vol.Required(
                CONF_POLL_INTERVAL, default=d(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=5,
                    max=300,
                    step=5,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
            vol.Required(
                CONF_OVER_LIMIT_DELAY,
                default=d(CONF_OVER_LIMIT_DELAY, DEFAULT_OVER_LIMIT_DELAY),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=600,
                    step=5,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
            vol.Required(
                CONF_RESTORE_DELAY, default=d(CONF_RESTORE_DELAY, DEFAULT_RESTORE_DELAY)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=3600,
                    step=10,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
            vol.Required(
                CONF_WRITE_COOLDOWN, default=d(CONF_WRITE_COOLDOWN, DEFAULT_WRITE_COOLDOWN)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=5,
                    max=300,
                    step=5,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
            vol.Required(
                CONF_CONTROL_MODE, default=d(CONF_CONTROL_MODE, MODE_STEP)
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[MODE_STEP, MODE_PROPORTIONAL],
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="control_mode",
                )
            ),
            vol.Required(
                CONF_VOLTAGE, default=d(CONF_VOLTAGE, DEFAULT_VOLTAGE)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=100,
                    max=400,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="V",
                )
            ),
            vol.Required(
                CONF_PHASES, default=d(CONF_PHASES, DEFAULT_PHASES)
            ): NumberSelector(
                NumberSelectorConfig(min=1, max=3, step=1, mode=NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_MIN_AMPS, default=d(CONF_MIN_AMPS, DEFAULT_MIN_AMPS)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=32,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="A",
                )
            ),
            vol.Required(
                CONF_MAX_AMPS, default=d(CONF_MAX_AMPS, DEFAULT_MAX_AMPS)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=80,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="A",
                )
            ),
            vol.Required(
                CONF_AMPS_STEP, default=d(CONF_AMPS_STEP, DEFAULT_AMPS_STEP)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=16,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="A",
                )
            ),
            vol.Optional(
                CONF_TESLA_AMPS_ENTITY, default=d(CONF_TESLA_AMPS_ENTITY, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
            vol.Optional(
                CONF_TESLA_SWITCH_ENTITY, default=d(CONF_TESLA_SWITCH_ENTITY, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
            vol.Required(
                CONF_TESLA_STOP_BELOW_MIN,
                default=d(CONF_TESLA_STOP_BELOW_MIN, True),
            ): BooleanSelector(),
            vol.Optional(
                CONF_ZENDURE_POWER_ENTITY, default=d(CONF_ZENDURE_POWER_ENTITY, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
            vol.Optional(
                CONF_ZENDURE_ACTUAL_POWER_ENTITY,
                default=d(CONF_ZENDURE_ACTUAL_POWER_ENTITY, ""),
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
            vol.Required(
                CONF_ZENDURE_MIN_POWER,
                default=d(CONF_ZENDURE_MIN_POWER, DEFAULT_ZENDURE_MIN_POWER),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=10000,
                    step=10,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="W",
                )
            ),
            vol.Optional(
                CONF_CHARGER_POWER_SENSOR, default=d(CONF_CHARGER_POWER_SENSOR, "")
            ): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor",
                    device_class=[
                        SensorDeviceClass.POWER,
                        SensorDeviceClass.APPARENT_POWER,
                    ],
                )
            ),
        }
    )


def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize optional entity fields (empty string -> None)."""
    data = dict(user_input)
    for key in OPTIONAL_TEXT_ENTITY_KEYS:
        value = data.get(key)
        if isinstance(value, str):
            value = value.strip()
            if not value:
                data[key] = None
                continue
            cv.entity_id(value)
            data[key] = value
    return data


class ContractLoadManagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial config flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> vol.Schema | Any:
        """Ask for the sensors, limit and controllable loads."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                data = _normalize(user_input)
            except vol.Invalid:
                errors["base"] = "invalid_entity"
            else:
                await self.async_set_unique_id(data[CONF_POWER_SENSOR])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return ContractLoadManagerOptionsFlow()


class ContractLoadManagerOptionsFlow(OptionsFlow):
    """Handle the options flow (same fields as the initial setup)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> vol.Schema | Any:
        """Manage the options."""
        if user_input is not None:
            try:
                data = _normalize(user_input)
            except vol.Invalid:
                return self.async_show_form(
                    step_id="init",
                    data_schema=_build_schema(user_input),
                    errors={"base": "invalid_entity"},
                )
            return self.async_create_entry(data=data)
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init", data_schema=_build_schema(current)
        )
