"""Constants for the Contract Load Manager integration."""

from typing import Final

DOMAIN: Final = "contract_load_manager"
VERSION: Final = "1.2.1"

CONF_POWER_SENSOR: Final = "power_sensor"
CONF_CONTRACT_LIMIT: Final = "contract_limit"
CONF_SAFETY_MARGIN: Final = "safety_margin_percent"
CONF_RESTORE_HYSTERESIS: Final = "restore_hysteresis_percent"
CONF_POLL_INTERVAL: Final = "poll_interval"
CONF_OVER_LIMIT_DELAY: Final = "over_limit_delay"
CONF_RESTORE_DELAY: Final = "restore_delay"
CONF_WRITE_COOLDOWN: Final = "write_cooldown"
CONF_CONTROL_MODE: Final = "control_mode"
CONF_VOLTAGE: Final = "voltage"
CONF_PHASES: Final = "phases"
CONF_MIN_AMPS: Final = "min_amps"
CONF_MAX_AMPS: Final = "max_amps"
CONF_AMPS_STEP: Final = "amps_step"
CONF_TESLA_AMPS_ENTITY: Final = "tesla_amps_entity"
CONF_TESLA_SWITCH_ENTITY: Final = "tesla_switch_entity"
CONF_TESLA_STOP_BELOW_MIN: Final = "tesla_stop_below_min"
CONF_ZENDURE_POWER_ENTITY: Final = "zendure_power_entity"
CONF_ZENDURE_ACTUAL_POWER_ENTITY: Final = "zendure_actual_power_entity"
CONF_ZENDURE_MIN_POWER: Final = "zendure_min_power"
CONF_CHARGER_POWER_SENSOR: Final = "charger_power_sensor"

MODE_STEP: Final = "step"
MODE_PROPORTIONAL: Final = "proportional"

STATE_OK: Final = "ok"
STATE_OVER_LIMIT: Final = "over_limit"
STATE_SHEDDING: Final = "shedding"
STATE_DISABLED: Final = "disabled"

DEFAULT_CONTRACT_LIMIT: Final = 9000.0
DEFAULT_SAFETY_MARGIN: Final = 5.0
DEFAULT_RESTORE_HYSTERESIS: Final = 10.0
DEFAULT_POLL_INTERVAL: Final = 10
DEFAULT_OVER_LIMIT_DELAY: Final = 15
DEFAULT_RESTORE_DELAY: Final = 60
DEFAULT_WRITE_COOLDOWN: Final = 15
DEFAULT_VOLTAGE: Final = 230
DEFAULT_PHASES: Final = 1
DEFAULT_MIN_AMPS: Final = 6
DEFAULT_MAX_AMPS: Final = 32
DEFAULT_AMPS_STEP: Final = 4
DEFAULT_ZENDURE_MIN_POWER: Final = 0.0
